import decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.sales.models import Kardex, ProductDetail, ProductSerial, ProductStore

from .models import Transfer

TRANSFER_OPERATION = 'TR'
TRANSFER_DOCUMENT = '09'  # Guia de remision


def get_product_unit(product):
    detail = ProductDetail.objects.filter(
        product=product, is_enabled=True).order_by('quantity_minimum').first()
    if detail is None:
        detail = ProductDetail.objects.filter(
            product=product).order_by('quantity_minimum').first()
    return detail.unit if detail else None


def get_price_for_store(product_store):
    last_kardex = Kardex.objects.filter(
        product_store=product_store).order_by('id').last()
    if last_kardex is not None:
        return decimal.Decimal(last_kardex.remaining_price or 0)
    product = product_store.product
    try:
        price = product.calculate_minimum_price_sale()
    except Exception:
        price = None
    return decimal.Decimal(price or 0)


def _last_kardex(product_store):
    return Kardex.objects.filter(product_store=product_store).order_by('id').last()


def _validate_details(transfer):
    errors = []
    if transfer.origin_store_id == transfer.destination_store_id:
        errors.append('El almacen de origen y destino deben ser diferentes.')

    details = list(transfer.details.select_related('product'))
    if not details:
        errors.append('Debe agregar al menos un producto al traspaso.')
        return errors

    seen_products = set()
    for detail in details:
        product = detail.product
        if product.id in seen_products:
            errors.append('El producto {} esta repetido en el traspaso.'.format(product.name))
        seen_products.add(product.id)

        if detail.quantity is None or detail.quantity <= 0:
            errors.append('La cantidad de {} debe ser mayor a cero.'.format(product.name))
            continue

        product_store = ProductStore.objects.filter(
            product=product, subsidiary_store=transfer.origin_store).first()
        if product_store is None:
            errors.append('{} no tiene stock en el almacen de origen.'.format(product.name))
            continue
        if product_store.stock < detail.quantity:
            errors.append(
                'Stock insuficiente de {}. Disponible: {} / Solicitado: {}.'.format(
                    product.name, product_store.stock, detail.quantity))
            continue

        if not product.is_serial:
            continue

        serials = list(detail.serials.all())
        try:
            requested = int(detail.quantity)
        except (TypeError, ValueError):
            requested = -1
        if decimal.Decimal(requested) != detail.quantity:
            errors.append(
                '{} maneja series: la cantidad debe ser un numero entero.'.format(product.name))
            continue
        if len(serials) != requested:
            errors.append(
                '{}: seleccione {} serie(s) para la cantidad indicada (seleccionadas: {}).'.format(
                    product.name, requested, len(serials)))
            continue

        serial_ids = [item.product_serial_id for item in serials if item.product_serial_id]
        if len(serial_ids) != len(set(serial_ids)):
            errors.append('{} tiene series repetidas en la seleccion.'.format(product.name))
            continue

        for item in serials:
            serial_obj = item.product_serial
            if serial_obj is None:
                errors.append(
                    'La serie {} ya no existe en el sistema.'.format(item.serial_number))
            elif serial_obj.status != 'C':
                errors.append(
                    'La serie {} no esta disponible para traslado.'.format(item.serial_number))
            elif serial_obj.product_store_id != product_store.id:
                errors.append(
                    'La serie {} no pertenece al almacen de origen.'.format(item.serial_number))
    return errors


def validate_transfer(transfer):
    return _validate_details(transfer)


def _register_out(product_store, quantity, price, remaining_quantity, transfer):
    Kardex.objects.create(
        operation='S',
        quantity=quantity,
        price_unit=price,
        price_total=quantity * price,
        remaining_quantity=remaining_quantity,
        remaining_price=price,
        remaining_price_total=remaining_quantity * price,
        product_store=product_store,
        type_document=TRANSFER_DOCUMENT,
        type_operation=TRANSFER_OPERATION,
        transfer=transfer,
    )


def _register_in(product_store, quantity, price, previous_quantity, previous_price, transfer):
    previous_total = previous_quantity * previous_price
    new_quantity = previous_quantity + quantity
    new_total = previous_total + (quantity * price)
    new_price = (new_total / new_quantity) if new_quantity else decimal.Decimal(0)

    Kardex.objects.create(
        operation='E',
        quantity=quantity,
        price_unit=price,
        price_total=quantity * price,
        remaining_quantity=new_quantity,
        remaining_price=new_price,
        remaining_price_total=new_total,
        product_store=product_store,
        type_document=TRANSFER_DOCUMENT,
        type_operation=TRANSFER_OPERATION,
        transfer=transfer,
    )
    return new_quantity


@transaction.atomic
def apply_transfer(transfer):
    """Confirma un traspaso: mueve stock, series y registra el kardex."""
    original = transfer
    transfer = Transfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.status == 'C':
        raise ValidationError('Este traspaso ya fue confirmado.')
    if transfer.status != 'B':
        raise ValidationError('El traspaso no se encuentra en estado borrador.')

    errors = _validate_details(transfer)
    if errors:
        raise ValidationError(errors)

    for detail in transfer.details.select_related('product', 'unit'):
        origin_store = ProductStore.objects.select_for_update().get(
            product=detail.product, subsidiary_store=transfer.origin_store)
        if origin_store.stock < detail.quantity:
            raise ValidationError(
                'Stock insuficiente de {}. Disponible: {} / Solicitado: {}.'.format(
                    detail.product.name, origin_store.stock, detail.quantity))
        price = get_price_for_store(origin_store)
        if price <= 0 and detail.price_unit:
            price = detail.price_unit

        new_origin_stock = origin_store.stock - detail.quantity
        _register_out(origin_store, detail.quantity, price, new_origin_stock, transfer)
        origin_store.stock = new_origin_stock
        origin_store.save(update_fields=['stock'])

        destination_store, _ = ProductStore.objects.get_or_create(
            product=detail.product,
            subsidiary_store=transfer.destination_store,
            defaults={'stock': 0},
        )
        destination_store = ProductStore.objects.select_for_update().get(
            pk=destination_store.pk)
        previous_quantity = decimal.Decimal(destination_store.stock or 0)
        last_kardex = _last_kardex(destination_store)
        if last_kardex is not None and last_kardex.remaining_quantity == previous_quantity:
            previous_price = decimal.Decimal(last_kardex.remaining_price or 0)
        else:
            previous_price = price

        destination_store.stock = _register_in(
            destination_store, detail.quantity, price,
            previous_quantity, previous_price, transfer)
        destination_store.save(update_fields=['stock'])

        if detail.product.is_serial:
            for item in detail.serials.select_related('product_serial'):
                serial_obj = item.product_serial
                if serial_obj is None or serial_obj.status != 'C' or \
                        serial_obj.product_store_id != origin_store.id:
                    raise ValidationError(
                        'La serie {} ya no esta disponible en el almacen de origen.'.format(
                            item.serial_number))
                serial_obj.product_store = destination_store
                serial_obj.save(update_fields=['product_store'])

    transfer.status = 'C'
    transfer.confirmed_at = timezone.now()
    transfer.save(update_fields=['status', 'confirmed_at'])

    # Mantener sincronizada la instancia recibida por el llamador.
    original.status = transfer.status
    original.confirmed_at = transfer.confirmed_at
    return transfer
