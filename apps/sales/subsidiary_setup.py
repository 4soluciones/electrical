from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.accounting.models import AccountingAccount, Cash
from apps.sales.models import (
    Kardex,
    OrderBill,
    Product,
    ProductStore,
    SubsidiaryStore,
    VoucherSerial,
    ensure_default_voucher_serials,
)


def user_can_manage_subsidiaries(user):
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return True
    if user.groups.filter(name__iexact='admin').exists():
        return True
    return user.has_perm('hrm.add_subsidiary') or user.has_perm('hrm.change_subsidiary')


def sales_store_for(subsidiary):
    store, created = SubsidiaryStore.objects.get_or_create(
        subsidiary=subsidiary,
        category='V',
        defaults={'name': 'VENTA'},
    )
    return store, created


def _opening_kardex(product_store, moment):
    return Kardex(
        operation='C',
        quantity=0,
        price_unit=0,
        price_total=0,
        remaining_quantity=product_store.stock or 0,
        remaining_price=0,
        remaining_price_total=0,
        product_store=product_store,
        type_document='00',
        type_operation='16',
        create_at=moment,
    )


def seed_sales_stock(store):
    existing_ids = set(
        ProductStore.objects.filter(subsidiary_store=store).values_list('product_id', flat=True)
    )
    missing_ids = list(Product.objects.exclude(id__in=existing_ids).values_list('id', flat=True))
    created_stores = []
    if missing_ids:
        created_stores = ProductStore.objects.bulk_create([
            ProductStore(product_id=product_id, subsidiary_store=store, stock=0)
            for product_id in missing_ids
        ])

    moment = timezone.now()
    kardex_rows = [_opening_kardex(product_store, moment) for product_store in created_stores]
    created_ids = [product_store.pk for product_store in created_stores if product_store.pk]

    missing_kardex = ProductStore.objects.filter(subsidiary_store=store).exclude(
        pk__in=created_ids
    ).annotate(
        has_kardex=Exists(Kardex.objects.filter(product_store=OuterRef('pk')))
    ).filter(has_kardex=False)
    kardex_rows.extend(_opening_kardex(product_store, moment) for product_store in missing_kardex)

    if kardex_rows:
        Kardex.objects.bulk_create(kardex_rows, batch_size=500)
    return len(created_stores), len(kardex_rows)


def ensure_sales_cash(subsidiary):
    if Cash.objects.filter(
        subsidiary=subsidiary,
        accounting_account__code__startswith='101',
    ).exists():
        return False, False

    reference = Cash.objects.filter(
        subsidiary__is_main=True,
        accounting_account__code__startswith='101',
    ).select_related('accounting_account').first()
    account = reference.accounting_account if reference and reference.accounting_account_id else None
    if account is None:
        account = AccountingAccount.objects.filter(code__startswith='101').order_by('code').first()
    if account is None:
        return False, True

    base_name = 'CAJA {}'.format((subsidiary.name or 'SUCURSAL').upper())[:100]
    name = base_name
    suffix = 2
    while Cash.objects.filter(name=name).exists():
        extra = ' {}'.format(suffix)
        name = base_name[:100 - len(extra)] + extra
        suffix += 1

    Cash.objects.create(
        name=name,
        subsidiary=subsidiary,
        accounting_account=account,
        initial=0,
        currency_type='S',
    )
    return True, False


def sync_voucher_serial(subsidiary, previous_serial=None):
    current = (subsidiary.serial or '').strip()
    previous = (previous_serial or '').strip()
    if previous and current and previous != current:
        for document_type in ('F', 'B'):
            full_old = '{}{}'.format(document_type, previous)
            already_used = OrderBill.objects.filter(
                serial__iexact=full_old,
                order__subsidiary=subsidiary,
            ).exists()
            row = VoucherSerial.objects.filter(
                subsidiary=subsidiary,
                document_type=document_type,
                purpose=VoucherSerial.PURPOSE_NORMAL,
                code=previous,
            ).first()
            code_taken = VoucherSerial.objects.filter(
                subsidiary=subsidiary,
                document_type=document_type,
                code=current,
            ).exclude(pk=row.pk if row else None).exists()
            if row and not already_used and not code_taken:
                row.code = current
                row.save()
    ensure_default_voucher_serials(subsidiary)
    return bool(current)


def provision_subsidiary(subsidiary, previous_serial=None):
    store, store_created = sales_store_for(subsidiary)
    products_created, kardex_created = seed_sales_stock(store)
    cash_created, cash_missing_account = ensure_sales_cash(subsidiary)
    serials_ready = sync_voucher_serial(subsidiary, previous_serial=previous_serial)
    return {
        'name': subsidiary.name,
        'store_created': store_created,
        'products_created': products_created,
        'kardex_created': kardex_created,
        'cash_created': cash_created,
        'cash_missing_account': cash_missing_account,
        'serials_ready': serials_ready,
    }


def ensure_product_on_all_sales_stores(product):
    moment = timezone.now()
    stores = SubsidiaryStore.objects.filter(category='V')
    for store in stores:
        product_store, created = ProductStore.objects.get_or_create(
            product=product,
            subsidiary_store=store,
            defaults={'stock': 0},
        )
        if created or not Kardex.objects.filter(product_store=product_store).exists():
            Kardex.objects.bulk_create([_opening_kardex(product_store, moment)])
