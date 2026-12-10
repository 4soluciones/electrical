import datetime
import decimal
import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from apps.hrm.views import get_subsidiary_by_user
from apps.sales.models import Product, ProductSerial, ProductStore, SubsidiaryStore

from .models import Transfer, TransferDetail, TransferDetailSerial
from .services import (
    apply_transfer, get_price_for_store, get_product_unit, validate_transfer,
)


def _stores():
    return SubsidiaryStore.objects.select_related('subsidiary').order_by(
        'subsidiary__name', 'name')


def _default_store(user):
    try:
        subsidiary = get_subsidiary_by_user(user)
    except Exception:
        subsidiary = None
    if subsidiary is not None:
        store = SubsidiaryStore.objects.filter(subsidiary=subsidiary).first()
        if store is not None:
            return store
    return SubsidiaryStore.objects.first()


def _parse_date(value, fallback=None):
    if not value:
        return fallback
    try:
        return datetime.datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return fallback


def _next_number(serie):
    last = Transfer.objects.filter(serie=serie).aggregate(
        Max('number'))['number__max'] or 0
    return last + 1


@login_required
def transfer_list(request):
    transfers = Transfer.objects.select_related(
        'origin_store__subsidiary', 'destination_store__subsidiary', 'user')

    date_start = _parse_date(request.GET.get('date_start'))
    date_end = _parse_date(request.GET.get('date_end'))
    status = request.GET.get('status', '')
    origin_id = request.GET.get('origin', '')
    destination_id = request.GET.get('destination', '')
    search = (request.GET.get('search') or '').strip()

    base_qs = transfers
    if date_start:
        base_qs = base_qs.filter(date__gte=date_start)
    if date_end:
        base_qs = base_qs.filter(date__lte=date_end)
    if status:
        base_qs = base_qs.filter(status=status)
    if origin_id:
        base_qs = base_qs.filter(origin_store_id=origin_id)
    if destination_id:
        base_qs = base_qs.filter(destination_store_id=destination_id)

    filtered = base_qs
    if search:
        filtered = filtered.filter(
            Q(serie__icontains=search) |
            Q(observation__icontains=search) |
            Q(details__product__name__icontains=search) |
            Q(details__product__code__icontains=search) |
            Q(details__product__barcode__icontains=search)
        ).distinct()

    summary = base_qs.aggregate(
        total=Count('id', distinct=True),
        units=Coalesce(Sum('details__quantity'), decimal.Decimal(0)),
        value=Coalesce(Sum(F('details__quantity') * F('details__price_unit')), decimal.Decimal(0)),
    )
    summary['confirmed'] = base_qs.filter(status='C').count()
    summary['draft'] = base_qs.filter(status='B').count()

    paginator = Paginator(filtered, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        # Reservado para futuras actualizaciones dinamicas de la grilla.
        pass

    return render(request, 'transfers/transfer_list.html', {
        'page_obj': page_obj,
        'transfers': page_obj.object_list,
        'stores': _stores(),
        'status_choices': Transfer.STATUS_CHOICES,
        'summary': summary,
        'filters': {
            'date_start': request.GET.get('date_start', ''),
            'date_end': request.GET.get('date_end', ''),
            'status': status,
            'origin': origin_id,
            'destination': destination_id,
            'search': search,
        },
        'querystring': query_params.urlencode(),
        'can_create': True,
    })


@login_required
def transfer_create(request):
    stores = _stores()
    if request.method == 'GET':
        default_origin = _default_store(request.user)
        default_destination = stores.exclude(pk=default_origin.pk).first() if default_origin else None
        return render(request, 'transfers/transfer_form.html', {
            'stores': stores,
            'default_origin': default_origin,
            'default_destination': default_destination,
            'today': datetime.date.today().strftime('%Y-%m-%d'),
            'default_serie': 'TR01',
            'next_number': _next_number('TR01'),
        })

    if request.method != 'POST':
        return JsonResponse(
            {'errors': ['Metodo no permitido.']}, status=405)

    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (TypeError, ValueError):
        return JsonResponse({'errors': ['Datos invalidos.']}, status=400)

    errors = []
    serie = (payload.get('serie') or 'TR01').strip().upper()[:10] or 'TR01'
    transfer_date = _parse_date(payload.get('date'), datetime.date.today())
    observation = (payload.get('observation') or '').strip()
    confirm = bool(payload.get('confirm'))

    try:
        origin = SubsidiaryStore.objects.get(pk=int(payload.get('origin_store') or 0))
    except (TypeError, ValueError, SubsidiaryStore.DoesNotExist):
        origin = None
        errors.append('Seleccione un almacen de origen valido.')
    try:
        destination = SubsidiaryStore.objects.get(
            pk=int(payload.get('destination_store') or 0))
    except (TypeError, ValueError, SubsidiaryStore.DoesNotExist):
        destination = None
        errors.append('Seleccione un almacen de destino valido.')

    if origin is not None and destination is not None and origin.pk == destination.pk:
        errors.append('El almacen de origen y destino deben ser diferentes.')

    raw_details = payload.get('details') or []
    if not raw_details:
        errors.append('Debe agregar al menos un producto al traspaso.')

    if errors:
        return JsonResponse({'errors': errors}, status=400)

    try:
        with transaction.atomic():
            transfer = Transfer(
                serie=serie,
                date=transfer_date,
                origin_store=origin,
                destination_store=destination,
                observation=observation,
                status='B',
                user=request.user if request.user.is_authenticated else None,
            )
            transfer.save()

            for item in raw_details:
                try:
                    product = Product.objects.get(pk=int(item.get('product') or 0))
                except (TypeError, ValueError, Product.DoesNotExist):
                    raise ValidationError('Uno de los productos seleccionados ya no existe.')

                try:
                    quantity = decimal.Decimal(str(item.get('quantity') or '0'))
                except (TypeError, ValueError, decimal.InvalidOperation):
                    raise ValidationError(
                        'La cantidad de {} no es valida.'.format(product.name))

                origin_store = ProductStore.objects.filter(
                    product=product, subsidiary_store=origin).first()
                price = get_price_for_store(origin_store) if origin_store else decimal.Decimal(0)

                detail = TransferDetail.objects.create(
                    transfer=transfer,
                    product=product,
                    unit=get_product_unit(product),
                    quantity=quantity,
                    price_unit=price,
                )

                serial_ids = item.get('serials') or []
                # Solo procesar/validar series para productos que manejan series.
                # Los productos sin serie no deben bloquear el traspaso.
                if product.is_serial:
                    for serial_id in serial_ids:
                        if serial_id in (None, '', 0, '0'):
                            continue
                        try:
                            serial_obj = ProductSerial.objects.get(pk=int(serial_id))
                        except (TypeError, ValueError, ProductSerial.DoesNotExist):
                            raise ValidationError(
                                'Una de las series seleccionadas ya no existe.')
                        TransferDetailSerial.objects.create(
                            detail=detail,
                            product_serial=serial_obj,
                            serial_number=serial_obj.serial_number or '',
                        )

            transfer_errors = validate_transfer(transfer)
            if transfer_errors:
                raise ValidationError(transfer_errors)

            if confirm:
                transfer = apply_transfer(transfer)
    except ValidationError as exc:
        return JsonResponse({'errors': exc.messages}, status=400)

    return JsonResponse({
        'success': True,
        'id': transfer.id,
        'number': transfer.display_number,
        'status': transfer.status,
        'detail_url': '/transfers/{}/'.format(transfer.id),
    })


@login_required
def transfer_detail(request, pk):
    transfer = get_object_or_404(
        Transfer.objects.select_related(
            'origin_store__subsidiary', 'destination_store__subsidiary', 'user'),
        pk=pk)
    details = list(transfer.details.select_related('product', 'unit').prefetch_related(
        'serials').order_by('product__name'))
    product_ids = [detail.product_id for detail in details]
    origin_stock = {
        row.product_id: row.stock
        for row in ProductStore.objects.filter(
            subsidiary_store=transfer.origin_store, product_id__in=product_ids)
    }
    destination_stock = {
        row.product_id: row.stock
        for row in ProductStore.objects.filter(
            subsidiary_store=transfer.destination_store, product_id__in=product_ids)
    }
    for detail in details:
        detail.origin_stock = origin_stock.get(detail.product_id, decimal.Decimal(0))
        detail.destination_stock = destination_stock.get(detail.product_id, decimal.Decimal(0))

    total_units = sum((detail.quantity for detail in details), decimal.Decimal(0))
    total_value = sum((detail.subtotal for detail in details), decimal.Decimal(0))

    return render(request, 'transfers/transfer_detail.html', {
        'transfer': transfer,
        'details': details,
        'total_units': total_units,
        'total_value': total_value,
        'validation_errors': validate_transfer(transfer) if transfer.status == 'B' else [],
    })


@login_required
def transfer_confirm(request, pk):
    if request.method != 'POST':
        return JsonResponse({'errors': ['Metodo no permitido.']}, status=405)
    transfer = get_object_or_404(Transfer, pk=pk)
    try:
        transfer = apply_transfer(transfer)
    except ValidationError as exc:
        return JsonResponse({'errors': exc.messages}, status=400)
    return JsonResponse({
        'success': True,
        'status': transfer.status,
        'message': 'Traspaso {} confirmado correctamente.'.format(transfer.display_number),
    })


@login_required
def transfer_delete(request, pk):
    if request.method != 'POST':
        return JsonResponse({'errors': ['Metodo no permitido.']}, status=405)
    transfer = get_object_or_404(Transfer, pk=pk)
    if transfer.status == 'C':
        return JsonResponse(
            {'errors': ['Un traspaso confirmado no puede eliminarse.']}, status=400)
    number = transfer.display_number
    transfer.delete()
    return JsonResponse({
        'success': True,
        'message': 'Borrador {} eliminado.'.format(number),
    })


@login_required
def api_products(request):
    origin_id = request.GET.get('origin_store')
    term = (request.GET.get('term') or '').strip()
    try:
        origin = SubsidiaryStore.objects.get(pk=int(origin_id))
    except (TypeError, ValueError, SubsidiaryStore.DoesNotExist):
        return JsonResponse({'results': []}, status=400)

    stores = ProductStore.objects.filter(
        subsidiary_store=origin, stock__gt=0, product__is_enabled=True
    ).select_related('product')

    raw_ids = (request.GET.get('ids') or '').strip()
    product_ids = [int(chunk) for chunk in raw_ids.split(',') if chunk.strip().isdigit()]
    if product_ids:
        stores = stores.filter(product_id__in=product_ids)
    elif term:
        stores = stores.filter(
            Q(product__name__icontains=term) |
            Q(product__code__icontains=term) |
            Q(product__barcode__icontains=term) |
            Q(product__name_search__icontains=term)
        )

    destination = None
    destination_id = request.GET.get('destination_store')
    if destination_id:
        destination = SubsidiaryStore.objects.filter(pk=destination_id).first()

    limit = 100 if product_ids else 25
    stores = list(stores.order_by('product__name')[:limit])
    destination_stock = {}
    if destination is not None and stores:
        destination_stock = {
            row.product_id: row.stock
            for row in ProductStore.objects.filter(
                subsidiary_store=destination,
                product_id__in=[row.product_id for row in stores],
            )
        }

    results = []
    for product_store in stores:
        product = product_store.product
        unit = get_product_unit(product)
        serials_count = 0
        if product.is_serial:
            serials_count = ProductSerial.objects.filter(
                product_store=product_store, status='C').count()
        results.append({
            'id': product.id,
            'name': product.name,
            'code': product.code or '',
            'barcode': product.barcode or '',
            'stock': str(product_store.stock),
            'dest_stock': str(destination_stock.get(product.id, 0)),
            'unit': unit.name if unit else '',
            'is_serial': product.is_serial,
            'serials_count': serials_count,
            'price': str(get_price_for_store(product_store)),
        })
    return JsonResponse({'results': results})


@login_required
def api_serials(request):
    origin_id = request.GET.get('origin_store')
    product_id = request.GET.get('product')
    try:
        origin = SubsidiaryStore.objects.get(pk=int(origin_id))
        product = Product.objects.get(pk=int(product_id))
    except (TypeError, ValueError, SubsidiaryStore.DoesNotExist, Product.DoesNotExist):
        return JsonResponse({'serials': []}, status=400)

    serials = ProductSerial.objects.filter(
        product_store__product=product,
        product_store__subsidiary_store=origin,
        status='C',
    ).order_by('serial_number').values('id', 'serial_number')
    return JsonResponse({'serials': list(serials)})


@login_required
def api_serial_lookup(request):
    """Busca series disponibles en el origen y devuelve la serie + su producto."""
    origin_id = request.GET.get('origin_store')
    destination_id = request.GET.get('destination_store')
    term = (request.GET.get('term') or '').strip()
    exact = request.GET.get('exact') in ('1', 'true', 'True')
    if not term:
        return JsonResponse({'results': []})
    try:
        origin = SubsidiaryStore.objects.get(pk=int(origin_id))
    except (TypeError, ValueError, SubsidiaryStore.DoesNotExist):
        return JsonResponse({'results': []}, status=400)

    destination = None
    if destination_id:
        try:
            destination = SubsidiaryStore.objects.get(pk=int(destination_id))
        except (TypeError, ValueError, SubsidiaryStore.DoesNotExist):
            destination = None

    qs = ProductSerial.objects.filter(
        product_store__subsidiary_store=origin,
        status='C',
    ).select_related('product_store__product', 'product_store')
    if exact:
        qs = qs.filter(serial_number__iexact=term)
    else:
        qs = qs.filter(serial_number__icontains=term)
    qs = qs.order_by('serial_number')[:12]

    serial_rows = list(qs)
    destination_stock = {}
    if destination is not None and serial_rows:
        product_ids = [s.product_store.product_id for s in serial_rows]
        destination_stock = {
            row.product_id: row.stock
            for row in ProductStore.objects.filter(
                subsidiary_store=destination, product_id__in=product_ids)
        }

    results = []
    for serial_obj in serial_rows:
        product_store = serial_obj.product_store
        product = product_store.product
        unit = get_product_unit(product)
        serials_count = ProductSerial.objects.filter(
            product_store=product_store, status='C').count()
        results.append({
            'serial': {
                'id': serial_obj.id,
                'number': serial_obj.serial_number or '',
            },
            'product': {
                'id': product.id,
                'name': product.name,
                'code': product.code or '',
                'barcode': product.barcode or '',
                'stock': str(product_store.stock),
                'dest_stock': str(destination_stock.get(product.id, 0)),
                'unit': unit.name if unit else '',
                'is_serial': bool(product.is_serial),
                'serials_count': serials_count,
                'price': str(get_price_for_store(product_store)),
            },
        })
    return JsonResponse({'results': results})


@login_required
def api_next_number(request):
    serie = (request.GET.get('serie') or 'TR01').strip().upper()[:10] or 'TR01'
    return JsonResponse({
        'serie': serie,
        'number': _next_number(serie),
        'display': '{}-{:08d}'.format(serie, _next_number(serie)),
    })
