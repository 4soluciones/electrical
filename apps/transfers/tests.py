import json
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.hrm.models import Subsidiary
from apps.sales.models import (
    Kardex, Product, ProductBrand, ProductDetail, ProductFamily, ProductSerial,
    ProductStore, SubsidiaryStore, Unit,
)

from .models import Transfer, TransferDetail, TransferDetailSerial
from .services import apply_transfer, get_price_for_store


class BaseTransferDataMixin:

    def build_base_data(self):
        self.user = User.objects.create_user(
            username='transfer_user', password='secret123')

        self.subsidiary_a = Subsidiary.objects.create(
            name='SEDE CENTRAL', ruc='20111111111')
        self.subsidiary_b = Subsidiary.objects.create(
            name='SEDE SUR', ruc='20222222222')

        self.store_a = SubsidiaryStore.objects.create(
            subsidiary=self.subsidiary_a, name='ALMACEN VENTAS CENTRAL', category='V')
        self.store_b = SubsidiaryStore.objects.create(
            subsidiary=self.subsidiary_b, name='ALMACEN VENTAS SUR', category='V')

        self.unit = Unit.objects.create(name='UND', description='Unidad')
        self.family = ProductFamily.objects.create(name='GENERAL')
        self.brand = ProductBrand.objects.create(name='GENERICA')

        self.product = Product.objects.create(
            name='PRODUCTO DE PRUEBA',
            code='PT-001',
            product_family=self.family,
            product_brand=self.brand,
            is_serial=False,
        )
        ProductDetail.objects.create(
            product=self.product,
            unit=self.unit,
            price_sale=Decimal('8.00'),
            quantity_minimum=1,
            price_purchase=Decimal('5.00'),
        )
        self.product_store_a = ProductStore.objects.create(
            product=self.product, subsidiary_store=self.store_a, stock=Decimal('10.00'))
        Kardex.objects.create(
            operation='E',
            quantity=Decimal('10.00'),
            price_unit=Decimal('5.00'),
            price_total=Decimal('50.00'),
            remaining_quantity=Decimal('10.00'),
            remaining_price=Decimal('5.00'),
            remaining_price_total=Decimal('50.00'),
            product_store=self.product_store_a,
            type_operation='02',
        )

    def make_transfer(self, quantity='3.00', origin=None, destination=None, confirm=False):
        transfer = Transfer.objects.create(
            serie='TR01',
            date='2026-12-09',
            origin_store=origin or self.store_a,
            destination_store=destination or self.store_b,
            user=self.user,
        )
        detail = TransferDetail.objects.create(
            transfer=transfer,
            product=self.product,
            unit=self.unit,
            quantity=Decimal(quantity),
            price_unit=Decimal('5.00'),
        )
        if confirm:
            apply_transfer(transfer)
        return transfer, detail


class TransferServiceTests(BaseTransferDataMixin, TestCase):

    def setUp(self):
        self.build_base_data()

    def test_transfer_between_sedes_moves_stock_and_kardex(self):
        transfer, detail = self.make_transfer(quantity='3.00', confirm=True)

        self.product_store_a.refresh_from_db()
        destination_store = ProductStore.objects.get(
            product=self.product, subsidiary_store=self.store_b)

        self.assertEqual(transfer.status, 'C')
        self.assertIsNotNone(transfer.confirmed_at)
        self.assertEqual(self.product_store_a.stock, Decimal('7.00'))
        self.assertEqual(destination_store.stock, Decimal('3.00'))

        out_kardex = Kardex.objects.get(
            product_store=self.product_store_a, operation='S', type_operation='TR')
        in_kardex = Kardex.objects.get(
            product_store=destination_store, operation='E', type_operation='TR')

        self.assertEqual(out_kardex.quantity, Decimal('3.00'))
        self.assertEqual(out_kardex.remaining_quantity, Decimal('7.00'))
        self.assertEqual(out_kardex.type_document, '09')
        self.assertEqual(out_kardex.get_type_operation_display(), 'TRASLADO')
        self.assertEqual(in_kardex.get_type_operation_display(), 'TRASLADO')
        self.assertEqual(out_kardex.transfer_id, transfer.id)
        self.assertEqual(in_kardex.transfer.display_number, transfer.display_number)
        self.assertEqual(in_kardex.quantity, Decimal('3.00'))
        self.assertEqual(in_kardex.remaining_quantity, Decimal('3.00'))
        self.assertEqual(in_kardex.remaining_price, Decimal('5.00'))

    def test_insufficient_stock_is_rejected(self):
        transfer, _ = self.make_transfer(quantity='11.00')
        with self.assertRaises(ValidationError):
            apply_transfer(transfer)

        self.product_store_a.refresh_from_db()
        self.assertEqual(self.product_store_a.stock, Decimal('10.00'))
        self.assertEqual(transfer.__class__.objects.get(pk=transfer.pk).status, 'B')

    def test_same_origin_and_destination_is_rejected(self):
        transfer, _ = self.make_transfer(origin=self.store_a, destination=self.store_a)
        with self.assertRaises(ValidationError):
            apply_transfer(transfer)

    def test_correlative_increments_per_serie(self):
        first, _ = self.make_transfer(quantity='1.00')
        second, _ = self.make_transfer(quantity='1.00')
        other = Transfer.objects.create(
            serie='TR02', origin_store=self.store_a, destination_store=self.store_b)
        next_first = Transfer.objects.create(
            serie='TR01', origin_store=self.store_a, destination_store=self.store_b)

        self.assertEqual(first.number, 1)
        self.assertEqual(second.number, 2)
        self.assertEqual(other.number, 1)
        self.assertEqual(next_first.number, 3)
        self.assertEqual(first.display_number, 'TR01-00000001')

    def test_transfer_inside_the_same_sede(self):
        store_same = SubsidiaryStore.objects.create(
            subsidiary=self.subsidiary_a, name='ALMACEN MERCADERIA', category='M')
        transfer, _ = self.make_transfer(
            quantity='2.00', origin=self.store_a, destination=store_same, confirm=True)

        self.product_store_a.refresh_from_db()
        destination_store = ProductStore.objects.get(
            product=self.product, subsidiary_store=store_same)
        self.assertEqual(transfer.status, 'C')
        self.assertEqual(self.product_store_a.stock, Decimal('8.00'))
        self.assertEqual(destination_store.stock, Decimal('2.00'))
        self.assertEqual(
            Kardex.objects.filter(product_store=destination_store, type_operation='TR').count(), 1)

    def test_confirmed_transfer_cannot_be_applied_twice(self):
        transfer, _ = self.make_transfer(quantity='2.00', confirm=True)
        with self.assertRaises(ValidationError):
            apply_transfer(transfer)
        self.product_store_a.refresh_from_db()
        self.assertEqual(self.product_store_a.stock, Decimal('8.00'))


class SerializedTransferTests(BaseTransferDataMixin, TestCase):

    def setUp(self):
        self.build_base_data()
        self.product.is_serial = True
        self.product.save(update_fields=['is_serial'])
        self.product_store_a.stock = Decimal('2.00')
        self.product_store_a.save(update_fields=['stock'])
        self.serial_one = ProductSerial.objects.create(
            product_store=self.product_store_a, serial_number='SER-001', status='C')
        self.serial_two = ProductSerial.objects.create(
            product_store=self.product_store_a, serial_number='SER-002', status='C')

    def _make_serial_transfer(self, serial_ids, quantity='2.00'):
        transfer = Transfer.objects.create(
            serie='TR01', origin_store=self.store_a, destination_store=self.store_b,
            user=self.user)
        detail = TransferDetail.objects.create(
            transfer=transfer, product=self.product, unit=self.unit,
            quantity=Decimal(quantity), price_unit=Decimal('5.00'))
        for serial_id in serial_ids:
            serial_obj = ProductSerial.objects.get(pk=serial_id)
            TransferDetailSerial.objects.create(
                detail=detail, product_serial=serial_obj,
                serial_number=serial_obj.serial_number)
        return transfer

    def test_serialized_transfer_moves_selected_serials(self):
        transfer = self._make_serial_transfer([self.serial_one.id, self.serial_two.id])
        apply_transfer(transfer)

        destination_store = ProductStore.objects.get(
            product=self.product, subsidiary_store=self.store_b)
        self.serial_one.refresh_from_db()
        self.serial_two.refresh_from_db()
        self.assertEqual(self.serial_one.product_store_id, destination_store.id)
        self.assertEqual(self.serial_two.product_store_id, destination_store.id)
        self.assertEqual(self.serial_one.status, 'C')
        self.assertEqual(destination_store.stock, Decimal('2.00'))

    def test_serial_count_must_match_quantity(self):
        transfer = self._make_serial_transfer([self.serial_one.id], quantity='2.00')
        with self.assertRaises(ValidationError):
            apply_transfer(transfer)

    def test_serial_from_other_store_is_rejected(self):
        other_store = ProductStore.objects.create(
            product=self.product, subsidiary_store=self.store_b, stock=Decimal('1.00'))
        foreign_serial = ProductSerial.objects.create(
            product_store=other_store, serial_number='SER-X', status='C')
        transfer = self._make_serial_transfer([self.serial_one.id, foreign_serial.id])
        with self.assertRaises(ValidationError):
            apply_transfer(transfer)


class TransferViewTests(BaseTransferDataMixin, TestCase):

    def setUp(self):
        self.build_base_data()
        self.client.force_login(self.user)

    def test_list_and_create_pages_render(self):
        response = self.client.get(reverse('transfers:transfer_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Traspaso de productos entre almacenes de sede')

        response = self.client.get(reverse('transfers:transfer_create'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nuevo traspaso')

    def test_create_draft_then_confirm(self):
        payload = {
            'date': '2026-12-09',
            'serie': 'TR01',
            'origin_store': self.store_a.id,
            'destination_store': self.store_b.id,
            'observation': 'Traslado de prueba',
            'confirm': False,
            'details': [{'product': self.product.id, 'quantity': '4.00', 'serials': []}],
        }
        response = self.client.post(
            reverse('transfers:transfer_create'),
            data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        data = json.loads(response.content.decode())
        transfer = Transfer.objects.get(pk=data['id'])
        self.assertEqual(transfer.status, 'B')
        self.product_store_a.refresh_from_db()
        self.assertEqual(self.product_store_a.stock, Decimal('10.00'))

        response = self.client.post(
            reverse('transfers:transfer_confirm', args=[transfer.id]))
        self.assertEqual(response.status_code, 200, response.content)
        transfer.refresh_from_db()
        self.product_store_a.refresh_from_db()
        self.assertEqual(transfer.status, 'C')
        self.assertEqual(self.product_store_a.stock, Decimal('6.00'))

        response = self.client.get(reverse('transfers:transfer_detail', args=[transfer.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'CONFIRMADO')

    def test_detail_shows_selected_serial_numbers(self):
        self.product.is_serial = True
        self.product.save(update_fields=['is_serial'])
        self.product_store_a.stock = Decimal('1.00')
        self.product_store_a.save(update_fields=['stock'])
        serial = ProductSerial.objects.create(
            product_store=self.product_store_a, serial_number='SER-VISIBLE-01', status='C')
        transfer = Transfer.objects.create(
            serie='TR01', origin_store=self.store_a, destination_store=self.store_b,
            user=self.user)
        detail = TransferDetail.objects.create(
            transfer=transfer, product=self.product, unit=self.unit,
            quantity=Decimal('1.00'), price_unit=Decimal('5.00'))
        TransferDetailSerial.objects.create(
            detail=detail, product_serial=serial, serial_number=serial.serial_number)

        response = self.client.get(reverse('transfers:transfer_detail', args=[transfer.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SER-VISIBLE-01')
        self.assertNotContains(response, '<details>')

    def test_create_and_confirm_in_one_request(self):
        payload = {
            'date': '2026-12-09',
            'serie': 'TR01',
            'origin_store': self.store_a.id,
            'destination_store': self.store_b.id,
            'confirm': True,
            'details': [{'product': self.product.id, 'quantity': '2.00', 'serials': []}],
        }
        response = self.client.post(
            reverse('transfers:transfer_create'),
            data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        data = json.loads(response.content.decode())
        transfer = Transfer.objects.get(pk=data['id'])
        self.assertEqual(transfer.status, 'C')
        destination_store = ProductStore.objects.get(
            product=self.product, subsidiary_store=self.store_b)
        self.assertEqual(destination_store.stock, Decimal('2.00'))

    def test_create_rejects_insufficient_stock(self):
        payload = {
            'date': '2026-12-09',
            'serie': 'TR01',
            'origin_store': self.store_a.id,
            'destination_store': self.store_b.id,
            'confirm': True,
            'details': [{'product': self.product.id, 'quantity': '99.00', 'serials': []}],
        }
        response = self.client.post(
            reverse('transfers:transfer_create'),
            data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content.decode())
        self.assertTrue(any('Stock insuficiente' in error for error in data['errors']))
        self.assertEqual(Transfer.objects.count(), 0)
        self.product_store_a.refresh_from_db()
        self.assertEqual(self.product_store_a.stock, Decimal('10.00'))

    def test_product_api_returns_only_products_with_stock_at_origin(self):
        response = self.client.get(reverse('transfers:api_products'), {
            'origin_store': self.store_a.id, 'term': 'PRUEBA'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode())
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['id'], self.product.id)
        self.assertEqual(Decimal(data['results'][0]['stock']), Decimal('10.00'))

        response = self.client.get(reverse('transfers:api_products'), {
            'origin_store': self.store_b.id, 'term': 'PRUEBA'})
        data = json.loads(response.content.decode())
        self.assertEqual(data['results'], [])
