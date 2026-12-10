import datetime

from django.conf import settings
from django.db import models
from django.db.models import Max


class Transfer(models.Model):
    """Cabecera de un traspaso de mercaderia entre almacenes."""

    STATUS_CHOICES = (
        ('B', 'BORRADOR'),
        ('C', 'CONFIRMADO'),
    )

    id = models.AutoField(primary_key=True)
    serie = models.CharField('Serie', max_length=10, default='TR01')
    number = models.PositiveIntegerField('Correlativo', default=0)
    date = models.DateField('Fecha', default=datetime.date.today)
    origin_store = models.ForeignKey(
        'sales.SubsidiaryStore', verbose_name='Almacen origen',
        on_delete=models.PROTECT, related_name='transfers_out')
    destination_store = models.ForeignKey(
        'sales.SubsidiaryStore', verbose_name='Almacen destino',
        on_delete=models.PROTECT, related_name='transfers_in')
    observation = models.TextField('Observacion', blank=True, null=True)
    status = models.CharField(
        'Estado', max_length=1, choices=STATUS_CHOICES, default='B')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Usuario',
        on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField('Creado el', auto_now_add=True)
    confirmed_at = models.DateTimeField('Confirmado el', null=True, blank=True)

    class Meta:
        verbose_name = 'Traspaso entre almacenes'
        verbose_name_plural = 'Traspasos entre almacenes'
        ordering = ['-created_at', '-id']
        unique_together = ('serie', 'number')

    def __str__(self):
        return self.display_number

    def save(self, *args, **kwargs):
        if not self.number:
            last_number = Transfer.objects.filter(
                serie=self.serie).aggregate(Max('number'))['number__max'] or 0
            self.number = last_number + 1
        super().save(*args, **kwargs)

    @property
    def display_number(self):
        return '{}-{:08d}'.format(self.serie, self.number)

    @property
    def is_confirmed(self):
        return self.status == 'C'

    @property
    def origin_label(self):
        store = self.origin_store
        if store.subsidiary_id:
            return '{} / {}'.format(store.subsidiary.name, store.name)
        return store.name

    @property
    def destination_label(self):
        store = self.destination_store
        if store.subsidiary_id:
            return '{} / {}'.format(store.subsidiary.name, store.name)
        return store.name

    def total_units(self):
        return sum((detail.quantity for detail in self.details.all()), 0)

    def total_value(self):
        return sum((detail.subtotal for detail in self.details.all()), 0)


class TransferDetail(models.Model):
    """Detalle del traspaso: producto, cantidad y costo unitario."""

    id = models.AutoField(primary_key=True)
    transfer = models.ForeignKey(
        'Transfer', verbose_name='Traspaso', on_delete=models.CASCADE,
        related_name='details')
    product = models.ForeignKey(
        'sales.Product', verbose_name='Producto', on_delete=models.PROTECT)
    unit = models.ForeignKey(
        'sales.Unit', verbose_name='Unidad', on_delete=models.SET_NULL,
        null=True, blank=True)
    quantity = models.DecimalField(
        'Cantidad', max_digits=10, decimal_places=2, default=0)
    price_unit = models.DecimalField(
        'Costo unitario', max_digits=30, decimal_places=15, default=0)

    class Meta:
        verbose_name = 'Detalle de traspaso'
        verbose_name_plural = 'Detalles de traspaso'

    def __str__(self):
        return '{} - {}'.format(self.product.name, self.quantity)

    @property
    def subtotal(self):
        return self.quantity * self.price_unit


class TransferDetailSerial(models.Model):
    """Series fisicas movidas en un detalle de traspaso."""

    id = models.AutoField(primary_key=True)
    detail = models.ForeignKey(
        'TransferDetail', verbose_name='Detalle', on_delete=models.CASCADE,
        related_name='serials')
    product_serial = models.ForeignKey(
        'sales.ProductSerial', verbose_name='Serie', on_delete=models.SET_NULL,
        null=True, blank=True)
    serial_number = models.CharField('Numero de serie', max_length=100)

    class Meta:
        verbose_name = 'Serie de traspaso'
        verbose_name_plural = 'Series de traspaso'
        ordering = ['serial_number']

    def __str__(self):
        return self.serial_number
