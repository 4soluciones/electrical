import decimal
from datetime import date, datetime, timedelta

from django.db import models
from django.contrib.auth.models import User
from django.db.models import Min, Sum, Avg
from django.utils import timezone

from apps.comercial import apps
from apps.hrm.models import Subsidiary, District, DocumentType
from apps.accounting.models import Cash, CashFlow

from imagekit.models import ImageSpecField
from imagekit.processors import ResizeToFill, Adjust


# Create your models here.


class Unit(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=5, unique=True)
    description = models.CharField('Descripcion', max_length=50, null=True, blank=True)
    is_enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Unidad de medida'
        verbose_name_plural = 'Unidades de medida'


class ProductFamily(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=45, unique=True)
    is_enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Familia'
        verbose_name_plural = 'Familias'


class ProductBrand(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=45, unique=True)
    is_enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Marca'
        verbose_name_plural = 'Marcas'


class ProductCategory(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=45, unique=True)
    is_enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Categoria'
        verbose_name_plural = 'Categorias'


class ProductSubcategory(models.Model):
    id = models.AutoField(primary_key=True)
    product_category = models.ForeignKey('ProductCategory', on_delete=models.CASCADE)
    name = models.CharField('Nombre', max_length=45)
    is_enabled = models.BooleanField('Habilitado', default=True)

    def __str__(self):
        return self.name

    class Meta:
        unique_together = ('product_category', 'name',)
        verbose_name = 'Subcategoria'
        verbose_name_plural = 'Subcategorias'


class SubsidiaryStore(models.Model):
    CATEGORY_CHOICES = (
        ('M', 'MERCADERIA'), ('I', 'INSUMO'), ('V', 'VENTA'), ('R', 'MANTENIMIENTO'), ('G', 'GLP'),
        ('O', 'OSINERGMIN'),)
    id = models.AutoField(primary_key=True)
    subsidiary = models.ForeignKey(Subsidiary, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField('Nombre', max_length=45)
    category = models.CharField('Categoria', max_length=1, choices=CATEGORY_CHOICES, default='M')

    def __str__(self):
        return self.name

    class Meta:
        unique_together = ('subsidiary', 'category',)
        verbose_name = 'Almacen de sucursal'
        verbose_name_plural = 'Almacenes de sucursal'


class Product(models.Model):
    TYPE_CHOICES = (('P', 'PRODUCTO'), ('S', 'SERVICIO'))
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=150)
    name_search = models.CharField('Nombre Buscador', max_length=500, null=True, blank=True)
    observation = models.CharField('Observacion', max_length=50, null=True, blank=True)
    code = models.CharField('Codigo', max_length=45, null=True, blank=True)
    stock_min = models.IntegerField('Stock Minimno', default=0)
    stock_max = models.IntegerField('Stock Maximo', default=0)
    product_family = models.ForeignKey('ProductFamily', on_delete=models.CASCADE)
    product_brand = models.ForeignKey('ProductBrand', on_delete=models.CASCADE)
    photo = models.ImageField(upload_to='product/', default='assets/empty.jpg', blank=True)
    photo_thumbnail = ImageSpecField([Adjust(contrast=1.2, sharpness=1.1), ResizeToFill(
        100, 100)], source='photo', format='JPEG', options={'quality': 90})
    barcode = models.CharField('Codigo de barras', max_length=45, null=True, blank=True)
    is_enabled = models.BooleanField('Habilitado', default=True)
    type_product = models.CharField('Tipo de Producto', max_length=1, choices=TYPE_CHOICES, default='P')
    is_serial = models.BooleanField('Tiene Serie', default=True)

    def __str__(self):
        return str(self.name) + " - " + str(self.code)

    def calculate_minimum_unit(self):
        response = ProductDetail.objects.filter(product__id=self.id, product__type_product='P').values('product__id').annotate(
            minimum=Min('quantity_minimum'))
        if response:
            return response[0].get('minimum')
        else:
            return 0

    def calculate_minimum_unit_id(self):
        response = self.productdetail_set.filter(quantity_minimum=self.calculate_minimum_unit(),
                                                 product__type_product='P').first().unit.id
        return response

    def calculate_minimum_price_sale(self):
        response = self.productdetail_set.filter(quantity_minimum=self.calculate_minimum_unit(),
                                                 product__type_product='P').first().price_sale
        return response

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'


class ProductDetail(models.Model):
    id = models.AutoField(primary_key=True)
    product = models.ForeignKey('Product', on_delete=models.CASCADE)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE)
    price_sale = models.DecimalField('Precio de Venta', max_digits=10, decimal_places=2, default=0)
    quantity_minimum = models.DecimalField('Cantidad Minima', max_digits=10, decimal_places=2, default=0)
    percentage_one = models.DecimalField('Porcentaje 1', max_digits=10, decimal_places=2, default=0)
    percentage_two = models.DecimalField('Porcentaje 2', max_digits=10, decimal_places=2, default=0)
    percentage_three = models.DecimalField('Porcentaje 3', max_digits=10, decimal_places=2, default=0)
    price_purchase = models.DecimalField('Precio de Compra', max_digits=10, decimal_places=2, default=0)
    price_purchase_dollar = models.DecimalField('Precio de Compra Dolares', max_digits=10, decimal_places=2, default=0)
    is_enabled = models.BooleanField('Habilitado', default=True)
    create_at = models.DateTimeField(null=True, blank=True)
    update_at = models.DateTimeField(auto_now=True)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return str(self.product.name) + " - " + str(self.unit.name)

    def get_price_sale_with_dot(self):
        return str(self.price_sale).replace(',', '.')

    def get_quantity_minimum_with_dot(self):
        return str(self.quantity_minimum).replace(',', '.')

    def get_calculate_price1(self):
        return round((self.percentage_one * self.price_purchase) / 100 + self.price_purchase, 2)

    def get_calculate_price2(self):
        return round((self.percentage_two * self.price_purchase) / 100 + self.price_purchase, 2)

    def get_calculate_price3(self):
        return round((self.percentage_three * self.price_purchase) / 100 + self.price_purchase, 2)

    def get_last_purchase_price_from_kardex(self):
        """
        Obtiene el último precio de compra registrado en el Kardex para este producto.
        Busca en todas las entradas de compra (con purchase_detail) ordenadas por fecha descendente.
        """
        # Importación local para evitar problemas de referencia circular
        from apps.sales.models import Kardex
        
        try:
            last_kardex = Kardex.objects.filter(
                product_store__product=self.product,
                operation='E',  # Entrada
                purchase_detail__isnull=False  # Que tenga purchase_detail (es una compra)
            ).order_by('-create_at', '-id').first()
            
            if last_kardex and last_kardex.price_unit:
                return float(last_kardex.price_unit)
        except Exception:
            pass
        return None

    def get_average_purchase_price(self):
        """
        Obtiene el precio promedio de todas las compras registradas en el Kardex para este producto.
        """
        # Importación local para evitar problemas de referencia circular
        from apps.sales.models import Kardex
        
        try:
            average_price = Kardex.objects.filter(
                product_store__product=self.product,
                operation='E',  # Entrada
                purchase_detail__isnull=False  # Que tenga purchase_detail (es una compra)
            ).aggregate(Avg('price_unit'))['price_unit__avg']
            
            if average_price:
                return float(average_price)
        except Exception:
            pass
        return None

    class Meta:
        unique_together = ('product', 'unit',)
        verbose_name = 'Presentacion'
        verbose_name_plural = 'Presentaciones'


class ProductStore(models.Model):
    STATUS_CHOICES = (('1', 'SIN CUADRE DE INVENTARIO'), ('2', 'INVENTARIADO'), ('3', 'EN PROCESO'),)
    id = models.AutoField(primary_key=True)
    product = models.ForeignKey('Product', verbose_name='Producto', on_delete=models.CASCADE)
    subsidiary_store = models.ForeignKey(
        'SubsidiaryStore', verbose_name='Almacen sucursal', on_delete=models.CASCADE, related_name='stores')
    stock = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status_inventory = models.CharField('Estado de Inventario', max_length=1, choices=STATUS_CHOICES, default='1', )

    def __str__(self):
        return self.product.name

    def get_stock_with_dot(self):
        return str(self.stock).replace(',', '.')

    class Meta:
        unique_together = ('product', 'subsidiary_store',)
        verbose_name = 'Almacen de producto (Lote)'
        verbose_name_plural = 'Almacenes de producto (Lotes)'


class ProductSerial(models.Model):
    STATUS_CHOICES = (('C', 'COMPRADO'), ('V', 'VENDIDO'), ('A', 'ANULADO'), ('P', 'PENDIENTE'), ('D', 'DEVUELTA'))
    id = models.AutoField(primary_key=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='C')
    product_store = models.ForeignKey('ProductStore', on_delete=models.CASCADE, null=True, blank=True)
    serial_number = models.CharField('Numero de Serie', max_length=100, null=True, blank=True)
    purchase_detail = models.ForeignKey('buys.PurchaseDetail', on_delete=models.SET_NULL, null=True, blank=True)
    order_detail = models.ForeignKey('sales.OrderDetail', on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class Supplier(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField('Nombre', max_length=200, unique=True)
    business_name = models.CharField('Razon social', max_length=200, null=True, blank=True)
    ruc = models.CharField('Ruc de la empresa', max_length=11, null=True, blank=True)
    phone = models.CharField('Telefono de la empresa', max_length=45, null=True, blank=True)
    address = models.CharField('Dirección de la empresa', max_length=200, null=True, blank=True)
    email = models.EmailField('Email de la empresa', max_length=50, null=True, blank=True)
    contact_names = models.CharField('Nombres del contacto', max_length=45, null=True, blank=True)
    contact_surnames = models.CharField(
        'Apellidos del contacto', max_length=90, null=True, blank=True)
    contact_document_number = models.CharField(
        'Numero de documento del contacto', max_length=15, null=True, blank=True)
    contact_phone = models.CharField('Telefono del contacto', max_length=45, null=True, blank=True)
    is_enabled = models.BooleanField('Habilitado', default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'


class ProductSupplier(models.Model):
    id = models.AutoField(primary_key=True)
    supplier = models.ForeignKey('Supplier', on_delete=models.CASCADE)
    product = models.ForeignKey('Product', on_delete=models.CASCADE)
    price_purchase = models.DecimalField(
        'Precio de Compra', max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return str(self.supplier.name) + " - " + str(self.product.name)

    class Meta:
        unique_together = ('supplier', 'product',)
        verbose_name = 'Precio segun proveedor'
        verbose_name_plural = 'Precios segun proveedor'


class Requirement(models.Model):
    STATUS_CHOICES = (('1', 'PENDIENTE'), ('2', 'APROBADO'), ('3', 'LIQUIDADO'),
                      ('4', 'OBSERVADO'), ('5', 'EN PROCESO'), ('6', 'ANULADO'),)
    TYPE_CHOICES = (('M', 'MERCADERIA'), ('I', 'INSUMO'),)
    id = models.AutoField(primary_key=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='1', )
    type = models.CharField('Tipo', max_length=1, choices=TYPE_CHOICES, default='M', )
    creation_date = models.DateField('Fecha de solicitud', null=True, blank=True)
    approval_date = models.DateField('Fecha de aprobación', null=True, blank=True)
    delivery_date = models.DateField('Fecha de entrega', null=True, blank=True)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE)

    def __str__(self):
        return str(self.id) + " - " + str(self.status)

    class Meta:
        verbose_name = 'Requerimiento'
        verbose_name_plural = 'Requerimientos'


class RequirementDetail(models.Model):
    CONDITION_CHOICES = (('P', 'PENDIENTE'), ('S', 'SOLICITADO'), ('A', 'ANULADO'),)
    product = models.ForeignKey('Product', on_delete=models.CASCADE)
    requirement = models.ForeignKey('Requirement', on_delete=models.CASCADE)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE)
    quantity = models.IntegerField('Cantidad', default=0)
    commentary = models.CharField(max_length=200, null=True, blank=True)
    condition = models.CharField('Estado', max_length=1, choices=CONDITION_CHOICES, default='P', )

    def __str__(self):
        return str(self.product.code) + " / " + str(self.requirement.id)

    class Meta:
        verbose_name = 'Detalle requerimiento'
        verbose_name_plural = 'Detalles de requerimiento'


class Client(models.Model):
    id = models.AutoField(primary_key=True)
    code = models.CharField('Codigo', max_length=20, null=True, blank=True)
    names = models.CharField(max_length=200, null=True, blank=True, unique=True)
    phone = models.CharField('Telefono', max_length=20, null=True, blank=True)
    email = models.EmailField('Correo electronico', max_length=50, null=True, blank=True)

    def __str__(self):
        return self.names

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'


class ClientType(models.Model):
    client = models.ForeignKey('Client', on_delete=models.CASCADE, )
    document_type = models.ForeignKey(DocumentType, on_delete=models.CASCADE)
    document_number = models.CharField(max_length=15, null=True, blank=True)

    def __str__(self):
        return str(self.document_number)

    class Meta:
        unique_together = ('document_number', 'document_type',)
        verbose_name = 'Tipo de Cliente'
        verbose_name_plural = 'Tipos de Clientes'


class ClientAddress(models.Model):
    client = models.ForeignKey('Client', on_delete=models.CASCADE, )
    address = models.CharField('Dirección', max_length=200, null=True, blank=True)
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True)
    reference = models.CharField('Referencia', max_length=400, null=True, blank=True)

    def __str__(self):
        return str(self.address)

    class Meta:
        verbose_name = 'Direccion de Cliente'
        verbose_name_plural = 'Direcciones del Clientes'


class ClientAssociate(models.Model):
    client = models.ForeignKey('Client', on_delete=models.CASCADE, )
    subsidiary = models.ForeignKey(Subsidiary, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.client.id)

    class Meta:
        verbose_name = 'Cliente Asociado'
        verbose_name_plural = 'Clientes Asociados'


class Order(models.Model):
    TYPE_CHOICES = (('V', 'VENTA'), ('T', 'COTIZACION'))
    VOUCHER_CHOICES = (('T', 'CONSIGNACION'), ('B', 'BOLETA'), ('F', 'FACTURA'), ('CO', 'COTIZACION'))
    STATUS_CHOICES = (('P', 'PENDIENTE'), ('C', 'COMPLETADO'), ('A', 'ANULADO'),)
    QUOTATION_CHOICES = (('P', 'PROYECTO'), ('O', 'OBRA'), ('0', 'OTRO'),)
    TYPE_CHOICES_PAYMENT = (('E', 'Efectivo'), ('D', 'Deposito'), ('C', 'Credito'), ('G', 'Consignacion'))
    HAS_ORDER_QUOTATION = (('S', 'SIN VENTA'), ('C', 'CON VENTA'), ('0', 'SOLO VENTA'))
    type = models.CharField('Tipo', max_length=1, choices=TYPE_CHOICES, default='V', )
    supplier = models.ForeignKey('Supplier', verbose_name='Proveedor',
                                 on_delete=models.SET_NULL, null=True, blank=True)
    subsidiary_store = models.ForeignKey(
        'SubsidiaryStore', verbose_name='Almacen Sucursal', on_delete=models.SET_NULL, null=True, blank=True)
    client = models.ForeignKey('Client', verbose_name='Cliente',
                               on_delete=models.SET_NULL, null=True, blank=True)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE)
    # requirement = models.ManyToManyField('Requirement', related_name='requirements', blank=True)
    operation_code = models.CharField(
        verbose_name='Codigo de operación', max_length=45, null=True, blank=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='P', )
    create_at = models.DateTimeField(null=True, blank=True)
    update_at = models.DateTimeField(auto_now=True)
    total = models.DecimalField('Total', max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField('Descuento', max_digits=10, decimal_places=2, default=0)
    distribution_mobil = models.ForeignKey('comercial.DistributionMobil', on_delete=models.SET_NULL, null=True,
                                           blank=True)
    correlative_sale = models.IntegerField('Correlativo', default=0)
    truck = models.ForeignKey('comercial.Truck', on_delete=models.SET_NULL, null=True,
                              blank=True)
    subsidiary = models.ForeignKey(Subsidiary, on_delete=models.SET_NULL, null=True, blank=True)
    validity_date = models.DateField('Fecha de validación hasta', null=True, blank=True)
    date_completion = models.CharField('Tiempo de entrega', max_length=100, null=True, blank=True, default=0)
    place_delivery = models.CharField('Lugar de entrega', max_length=300, null=True, blank=True, default=0)
    type_quotation = models.CharField('Tipo de cotizacion', max_length=1, choices=QUOTATION_CHOICES, default='0', )
    type_name_quotation = models.CharField('Tiempo de entrega', max_length=200, null=True, blank=True, default=0)
    observation = models.CharField('Observacion', max_length=200, null=True, blank=True, default=0)
    way_to_pay_type = models.CharField('Tipo de pago', max_length=1, choices=TYPE_CHOICES_PAYMENT, default='E', )
    has_quotation_order = models.CharField('Has Order Quotation', max_length=1, choices=HAS_ORDER_QUOTATION,
                                           default='0')
    order_sale_quotation = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                             related_name="order_quotation")
    voucher_type = models.CharField('Tipo de comprobante', max_length=2, choices=VOUCHER_CHOICES, default='T')
    pay_condition = models.CharField('Payment Condition', max_length=50, null=True, blank=True)
    issue_date = models.DateField('Fecha de emision', null=True, blank=True)
    correlative = models.CharField('Correlativo', max_length=10, null=True, blank=True)
    guide = models.ForeignKey('comercial.Guide', on_delete=models.SET_NULL, null=True,
                              blank=True)

    def __str__(self):
        return str(self.pk) + " / " + str(self.type) + " / "

    def total_repay_loan(self):
        response = decimal.Decimal(0.00)
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'], order__status__in=['P', 'C'])
        for d in order_detail_set:
            response = response + d.repay_loan()
        return response

    def total_repay_loan_with_vouchers(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'])
        for d in order_detail_set:
            response = response + d.repay_loan_with_vouchers()
        return response

    def total_return_loan(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'])
        for d in order_detail_set:
            response = response + d.return_loan()
        return response

    def total_remaining_repay_loan(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'], order__status__in=['P', 'C'])
        for d in order_detail_set:
            response = response + (d.multiply() - d.repay_loan())
        return round(response, 2)

    def total_remaining_repay_loan_ball(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'])
        for d in order_detail_set:
            if d.unit.name == 'B':
                response = response + (d.multiply() - d.repay_loan_ball())
        return round(response, 2)

    def total_remaining_return_loan(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'])
        for d in order_detail_set:
            if d.unit.name == 'B':
                response = response + (d.quantity_sold - d.return_loan())
        return round(response, 2)

    def total_ball_changes(self):
        response = 0
        order_detail_set = OrderDetail.objects.filter(order__id=self.pk, order__type__in=['R', 'V'])
        for d in order_detail_set:
            response = response + d.ball_changes()
        return response

    def total_cash_flow_spending(self):
        response = 0
        cash_flow_pay_spending_set = CashFlow.objects.filter(order__id=self.pk, type='S')
        for cf in cash_flow_pay_spending_set:
            response = response + cf.total
        return response

    def count_sales_details_b(self):
        return len(self.sales_details_b())

    def sales_details_b(self):
        _details = []
        for d in self.orderdetail_set.filter(unit__name='B'):
            if not d.validate_debt():
                _details.append(d)
        return _details

    def sum_total_details(self):
        response = 0
        if OrderDetail.objects.filter(order__id=self.pk).exists():
            for s in OrderDetail.objects.filter(order__id=self.pk):
                response = response + s.multiply()
        return response

    def get_document(self):
        order_bill_set = OrderBill.objects.filter(order=self.pk)
        if order_bill_set:
            order_bill_obj = order_bill_set.first()
            response = str(order_bill_obj.serial) + '-' + str(order_bill_obj.n_receipt).zfill(6)
        else:
            response = str(self.subsidiary.serial) + '-' + str(self.correlative_sale)
        return response

    class Meta:
        verbose_name = 'Orden'
        verbose_name_plural = 'Ordenes'


class OrderDetail(models.Model):
    STATUS_CHOICES = (('P', 'PENDIENTE'), ('E', 'EN PROCESO'),
                      ('C', 'COMPRADO'), ('V', 'VENDIDO'), ('A', 'ANULADO'),)
    order = models.ForeignKey('Order', on_delete=models.CASCADE, null=True, blank=True)
    product = models.ForeignKey('Product', on_delete=models.CASCADE)
    quantity_sold = models.DecimalField('Cantidad vendida', max_digits=10, decimal_places=3, default=0)
    quantity_purchased = models.DecimalField('Cantidad comprada', max_digits=10, decimal_places=2, default=0)
    quantity_requested = models.DecimalField('Cantidad solicitada', max_digits=10, decimal_places=2, default=0)
    price_unit = models.DecimalField('Precio unitario', max_digits=10, decimal_places=6, default=0)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE)
    commentary = models.CharField(max_length=800, null=True, blank=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='P', )

    def __str__(self):
        return str(self.product.code) + " / " + str(self.status)

    def multiply(self):
        return self.quantity_sold * self.price_unit

    def return_loan(self):
        response = 0
        loan_payment_set = LoanPayment.objects.filter(order_detail=self.pk).values(
            'order_detail').annotate(totals=Sum('quantity'))
        if loan_payment_set.count() > 0:
            response = loan_payment_set[0].get('totals')
        return response

    def repay_loan(self):
        response = 0
        loan_payment_set = LoanPayment.objects.filter(order_detail=self.pk, quantity=0).values(
            'order_detail').annotate(totals=Sum('price'))
        if loan_payment_set.count() > 0:
            response = loan_payment_set[0].get('totals')
        return round(response, 2)

    def repay_loan_ball(self):
        response = 0
        loan_payment_set = LoanPayment.objects.filter(order_detail=self.pk)
        for lp in loan_payment_set:
            response = response + (lp.quantity * (lp.price + lp.discount))
        return response

    def ball_changes(self):
        response = 0
        ball_change_set = BallChange.objects.filter(order_detail=self.pk).values(
            'order_detail').annotate(totals=Sum('quantity'))
        if ball_change_set.count() > 0:
            response = ball_change_set[0].get('totals')
        return response

    def repay_loan_with_vouchers(self):
        response = 0
        loan_payment_set = LoanPayment.objects.filter(order_detail=self.pk)
        for lp in loan_payment_set:
            if lp.price > 0:
                transaction_payment = lp.transactionpayment_set.first()
                if transaction_payment and transaction_payment.type == 'F':
                    response = response + transaction_payment.number_of_vouchers
        return response

    def multiply_return_loan(self):
        return self.return_loan() * self.price_unit

    def validate_debt(self):
        response = False
        if self.quantity_sold == self.return_loan():
            response = True
        return response

    class Meta:
        verbose_name = 'Detalle orden'
        verbose_name_plural = 'Detalles de orden'


class TransactionPayment(models.Model):
    TYPE_CHOICES = (
        ('E', 'Efectivo'), ('D', 'Deposito'), ('C', 'Credito'), ('G', 'Consignacion'), ('Y', 'Yape'), ('L', 'Letra'), ('EC', 'En Cartera'))
    id = models.AutoField(primary_key=True)
    payment = models.DecimalField('Pago', max_digits=10, decimal_places=2, default=0)
    type = models.CharField('Tipo de pago', max_length=2, choices=TYPE_CHOICES, default='E', )
    order = models.ForeignKey('Order', on_delete=models.SET_NULL, null=True, blank=True)
    operation_code = models.CharField(
        verbose_name='Codigo de operación', max_length=45, null=True, blank=True)
    number_of_vouchers = models.DecimalField('Vales FISE', max_digits=10, decimal_places=2, default=0)
    loan_payment = models.ForeignKey('LoanPayment', on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.order.id) + " - " + str(self.type) + " - " + str(self.payment)

    def get_cash_flow(self):
        response = None
        if self.type == 'D':
            cash_flow_set = CashFlow.objects.filter(type='D',
                                                    total=self.payment,
                                                    order=self.loan_payment.order_detail.order,
                                                    operation_code=self.operation_code)
            if cash_flow_set:
                response = cash_flow_set.last()
        return response

    class Meta:
        verbose_name = 'Transacción de pago'
        verbose_name_plural = 'Transacciones de pago'


class Kardex(models.Model):
    OPERATION_CHOICES = (('E', 'Entrada'), ('S', 'Salida'), ('C', 'Inventario inicial'), ('CI', 'Cuadre de Inventario'))
    DOCUMENT_CHOICES = (('00', 'OTROS'), ('01', 'FACTURA'), ('03', 'BOLETA DE VENTA'), ('07', 'NOTE DE CREDITO'),
                     ('08', 'NOTA DE DEBITO'), ('09', 'GUIA DE REMISION'))
    TYPE_OPERATION_CHOICES = (('01', 'VENTA'), ('02', 'COMPRA'), ('05', 'DEVOLUCION RECIBIDA'), ('06', 'DEVOLUCION ENTREGADA'),
                      ('11', 'TRANSFERENCIA ENTRE ALMACENES'), ('TR', 'TRASLADO'), ('12', 'RETIRO'), ('13', 'MERMAS'),
                      ('16', 'SALDO INICIAL'), ('09', 'DONACION'), ('99', 'OTROS'))
    id = models.AutoField(primary_key=True)
    operation = models.CharField('Tipo de operación', max_length=2,
                                 choices=OPERATION_CHOICES, default='C', )
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    price_unit = models.DecimalField('Precio unitario', max_digits=30, decimal_places=15, default=0)
    price_total = models.DecimalField('Precio total', max_digits=30, decimal_places=15, default=0)
    remaining_quantity = models.DecimalField('Cantidad restante', max_digits=10, decimal_places=2, default=0)
    remaining_price = models.DecimalField(
        'Precio restante', max_digits=30, decimal_places=15, default=0)
    remaining_price_total = models.DecimalField(
        'Precio total restante', max_digits=30, decimal_places=15, default=0)
    product_store = models.ForeignKey(
        'ProductStore', on_delete=models.SET_NULL, null=True, blank=True)
    order_detail = models.ForeignKey('OrderDetail', on_delete=models.SET_NULL, null=True, blank=True)
    purchase_detail = models.ForeignKey('buys.PurchaseDetail', on_delete=models.SET_NULL, null=True, blank=True)
    guide_detail = models.ForeignKey('comercial.GuideDetail', on_delete=models.SET_NULL, null=True, blank=True)
    requirement_detail = models.ForeignKey('buys.RequirementDetail_buys', on_delete=models.SET_NULL, null=True,
                                           blank=True)
    programming_invoice = models.ForeignKey('buys.Programminginvoice', on_delete=models.SET_NULL, null=True, blank=True)
    create_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    manufacture_detail = models.ForeignKey('ManufactureDetail', on_delete=models.SET_NULL, null=True, blank=True)
    manufacture_recipe = models.ForeignKey('ManufactureRecipe', on_delete=models.SET_NULL, null=True, blank=True)
    distribution_detail = models.ForeignKey('comercial.DistributionDetail', on_delete=models.SET_NULL, null=True,
                                            blank=True)
    loan_payment = models.ForeignKey('LoanPayment', on_delete=models.SET_NULL, null=True, blank=True)
    ball_change = models.ForeignKey('BallChange', on_delete=models.SET_NULL, null=True, blank=True)
    advance_detail = models.ForeignKey('comercial.ClientAdvancementDetail', on_delete=models.SET_NULL, null=True,
                                       blank=True)
    inventory = models.ForeignKey('Inventory', on_delete=models.SET_NULL, null=True, blank=True)
    credit_note_detail = models.ForeignKey('sales.CreditNoteDetail', on_delete=models.SET_NULL, null=True, blank=True)
    type_document = models.CharField('Tipo de documento', max_length=2, choices=DOCUMENT_CHOICES, default='00')
    type_operation = models.CharField('Tipo de operación', max_length=2, choices=TYPE_OPERATION_CHOICES, default='99')
    purchase_return_detail = models.ForeignKey('buys.PurchaseReturnDetail', on_delete=models.SET_NULL, null=True, blank=True)
    transfer = models.ForeignKey(
        'transfers.Transfer', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='kardex_entries')

    class Meta:
        verbose_name = 'Registro de Kardex'
        verbose_name_plural = 'Registros de Kardex'


class OrderBill(models.Model):
    STATUS_CHOICES = (('E', 'Emitido'), ('A', 'Anulado'),)
    TYPE_CHOICES = (('1', 'Factura'), ('2', 'Boleta'),)
    IS_DEMO_CHOICES = (('D', 'Demo'), ('P', 'Produccion'),)
    order = models.OneToOneField('Order', on_delete=models.CASCADE, primary_key=True)
    serial = models.CharField('Serie', max_length=5, null=True, blank=True)
    type = models.CharField('Tipo de Comprobante', max_length=2, choices=TYPE_CHOICES)
    n_receipt = models.IntegerField('Numero de Comprobante', default=0)
    sunat_status = models.CharField('Sunat Status', max_length=5, null=True, blank=True)
    sunat_description = models.CharField('Sunat descripcion', max_length=500, null=True, blank=True)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE)
    sunat_enlace_pdf = models.CharField('Sunat Enlace Pdf', max_length=500, null=True, blank=True)
    # total = models.DecimalField('Monto Total', max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(null=True, blank=True)
    code_qr = models.CharField('Codigo QR', max_length=500, null=True, blank=True)
    code_hash = models.CharField('Codigo Hash', max_length=500, null=True, blank=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES)
    invoice_id = models.IntegerField(default=0)

    def __str__(self):
        return str(self.order.id)

    class Meta:
        verbose_name = 'Registro de Comprobante'
        verbose_name_plural = 'Registros de Comprobantes'


class VoucherSerial(models.Model):
    PURPOSE_NORMAL = 'N'
    PURPOSE_PAST = 'P'
    PURPOSE_CHOICES = (
        (PURPOSE_NORMAL, 'Normal'),
        (PURPOSE_PAST, 'Fecha pasada'),
    )
    DOCUMENT_CHOICES = (
        ('F', 'Factura'),
        ('B', 'Boleta'),
    )

    subsidiary = models.ForeignKey(
        Subsidiary, on_delete=models.CASCADE, related_name='voucher_serials'
    )
    document_type = models.CharField('Tipo de comprobante', max_length=1, choices=DOCUMENT_CHOICES)
    code = models.CharField('Código de serie', max_length=4)
    purpose = models.CharField('Uso', max_length=1, choices=PURPOSE_CHOICES, default=PURPOSE_NORMAL)
    max_past_days = models.PositiveSmallIntegerField(
        'Días máximos hacia atrás', default=0,
        help_text='Sin contar el día actual. Factura: 3, Boleta: 5. Cero en serie normal.'
    )
    is_active = models.BooleanField('Activo', default=True)
    description = models.CharField('Descripción', max_length=100, null=True, blank=True)

    class Meta:
        verbose_name = 'Serie de comprobante'
        verbose_name_plural = 'Series de comprobantes'
        unique_together = ('subsidiary', 'document_type', 'code')
        ordering = ['document_type', 'purpose', 'code']

    def __str__(self):
        return self.full_serial

    @property
    def full_serial(self):
        return '{}{}'.format(self.document_type, self.code)

    @property
    def allows_past_date(self):
        return self.purpose == self.PURPOSE_PAST

    @property
    def sunat_type(self):
        return '1' if self.document_type == 'F' else '2'

    def save(self, *args, **kwargs):
        if self.purpose == self.PURPOSE_NORMAL:
            self.max_past_days = 0
        elif not self.max_past_days:
            self.max_past_days = 3 if self.document_type == 'F' else 5
        super().save(*args, **kwargs)


def ensure_default_voucher_serials(subsidiary):
    if subsidiary is None or not subsidiary.serial:
        return
    code = str(subsidiary.serial).strip()
    for document_type in ('F', 'B'):
        VoucherSerial.objects.get_or_create(
            subsidiary=subsidiary,
            document_type=document_type,
            code=code,
            defaults={
                'purpose': VoucherSerial.PURPOSE_NORMAL,
                'is_active': True,
                'description': 'Serie principal',
                'max_past_days': 0,
            }
        )


def resolve_voucher_serial(subsidiary, document_type, posted_serial=''):
    if document_type not in ('F', 'B') or subsidiary is None:
        return None
    ensure_default_voucher_serials(subsidiary)
    qs = VoucherSerial.objects.filter(
        subsidiary=subsidiary,
        document_type=document_type,
        is_active=True,
    )
    posted_serial = (posted_serial or '').strip().upper()
    if posted_serial:
        code = posted_serial[1:] if posted_serial.startswith(document_type) else posted_serial
        match = qs.filter(code=code).first()
        if match:
            return match
    default = qs.filter(purpose=VoucherSerial.PURPOSE_NORMAL).order_by('id').first()
    if default:
        return default
    return qs.order_by('id').first()


def get_last_issue_date_for_serial(full_serial, sunat_type):
    last_bill = (
        OrderBill.objects
        .filter(serial=full_serial, type=sunat_type)
        .select_related('order')
        .order_by('n_receipt')
        .last()
    )
    if last_bill and last_bill.order and last_bill.order.issue_date:
        return last_bill.order.issue_date
    return None


def get_issue_date_limits(voucher_serial, today=None, last_issue_date=None):
    today = today or timezone.localdate()
    if voucher_serial and voucher_serial.allows_past_date:
        max_days = voucher_serial.max_past_days or (3 if voucher_serial.document_type == 'F' else 5)
        min_date = today - timedelta(days=max_days)
        max_date = today - timedelta(days=1)
        last_issue = last_issue_date
        if last_issue is None:
            last_issue = get_last_issue_date_for_serial(voucher_serial.full_serial, voucher_serial.sunat_type)
        if last_issue and last_issue > min_date:
            min_date = last_issue
        return min_date, max_date, True
    return today, today, False


def validate_voucher_issue_date(document_type, voucher_serial, issue_date_value, today=None):
    today = today or timezone.localdate()
    if document_type not in ('F', 'B'):
        return True, None
    if isinstance(issue_date_value, str):
        try:
            issue_date_value = datetime.strptime(issue_date_value, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return False, 'La fecha de emisión no es válida.'
    if issue_date_value is None:
        return False, 'Debe indicar la fecha de emisión.'

    min_date, max_date, allows_past = get_issue_date_limits(voucher_serial, today)
    if min_date > max_date:
        return False, (
            'No se puede emitir en la serie {} porque el último comprobante ya tiene una fecha '
            'fuera del rango permitido hacia atrás.'.format(
                voucher_serial.full_serial if voucher_serial else ''
            )
        )
    if issue_date_value < min_date or issue_date_value > max_date:
        if allows_past and voucher_serial:
            return False, (
                'La serie {} solo permite fechas de emisión entre {} y {} '
                '(hasta {} días atrás, sin contar el día actual).'.format(
                    voucher_serial.full_serial,
                    min_date.strftime('%d/%m/%Y'),
                    max_date.strftime('%d/%m/%Y'),
                    voucher_serial.max_past_days,
                )
            )
        return False, 'La serie normal solo permite emitir con la fecha de hoy.'
    return True, None


def user_can_use_past_serial(user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return user.groups.filter(name__iexact='admin').exists()


def serialize_voucher_serial(item):
    return {
        'id': item.id,
        'serial': item.full_serial,
        'code': item.code,
        'purpose': item.purpose,
        'label': item.full_serial,
        'allows_past_date': item.allows_past_date,
        'max_past_days': item.max_past_days,
        'description': item.description or '',
    }


def get_active_voucher_serials(subsidiary, document_type, include_past=True):
    if document_type not in ('F', 'B') or subsidiary is None:
        return []

    def _query():
        qs = VoucherSerial.objects.filter(
            subsidiary=subsidiary,
            document_type=document_type,
            is_active=True,
        )
        if not include_past:
            qs = qs.filter(purpose=VoucherSerial.PURPOSE_NORMAL)
        return list(qs.order_by('purpose', 'code'))

    serials = _query()
    if not serials:
        ensure_default_voucher_serials(subsidiary)
        serials = _query()
    return serials


def pick_voucher_serial(serials, document_type, posted_serial=''):
    posted_serial = (posted_serial or '').strip().upper()
    if posted_serial:
        code = posted_serial[1:] if posted_serial.startswith(document_type) else posted_serial
        for item in serials:
            if item.code == code:
                return item
    for item in serials:
        if item.purpose == VoucherSerial.PURPOSE_NORMAL:
            return item
    return serials[0] if serials else None


def serialize_voucher_serials(subsidiary, document_type, include_past=True):
    return [
        serialize_voucher_serial(item)
        for item in get_active_voucher_serials(subsidiary, document_type, include_past=include_past)
    ]


class ProductRecipe(models.Model):
    product_input = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='inputs')
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='recipes')
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE)
    price = models.DecimalField('Precio Unitario', max_digits=10, decimal_places=2, default=0)

    # total = models.DecimalField('Precio Total', max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return str(self.pk)

    def get_price_with_dot(self):
        return str(self.price).replace(',', '.')

    def get_quantity_with_dot(self):
        return str(self.quantity).replace(',', '.')

    class Meta:
        verbose_name = 'Registro de Receta'
        verbose_name_plural = 'Registros de Recetas'


class Manufacture(models.Model):
    code = models.CharField('Numero de comprobante', max_length=45, null=True, blank=True)
    total = models.DecimalField('Precio Total', max_digits=10, decimal_places=2, default=0)
    subsidiary = models.ForeignKey(Subsidiary, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = 'Registro de Orden Fabricacion'
        verbose_name_plural = 'Registros de Ordenes de Fabricaciones'


class ManufactureAction(models.Model):
    STATUS_CHOICES = (('1', 'PENDIENTE'), ('2', 'APROBADO'), ('3', 'EN PRODUCCION'),
                      ('4', 'FINALIZADO'), ('5', 'ANULADO'),)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    manufacture = models.ForeignKey('Manufacture', on_delete=models.CASCADE)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='1', )

    def __str__(self):
        return str(self.id)


class ManufactureDetail(models.Model):
    manufacture = models.ForeignKey('Manufacture', on_delete=models.CASCADE)
    product_manufacture = models.ForeignKey('Product', on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    price = models.DecimalField('Precio', max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return str(self.id)

    class Meta:
        unique_together = ('manufacture', 'product_manufacture')
        verbose_name = 'Registro de Detalles de Fabricacion'
        verbose_name_plural = 'Registros de Detalle de Fabricaciones'


class ManufactureRecipe(models.Model):
    manufacture_detail = models.ForeignKey('ManufactureDetail', on_delete=models.CASCADE)
    product_input = models.ForeignKey('Product', on_delete=models.CASCADE)
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return str(self.id)


class LoanPayment(models.Model):
    TYPE_CHOICES = (('V', 'Venta'), ('C', 'Compra'),)
    id = models.AutoField(primary_key=True)
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    price = models.DecimalField('Precio', max_digits=30, decimal_places=15, default=0)
    discount = models.DecimalField('Descuento', max_digits=30, decimal_places=15, default=0)
    product = models.ForeignKey('Product', on_delete=models.SET_NULL, null=True, blank=True)
    order_detail = models.ForeignKey('OrderDetail', on_delete=models.SET_NULL, null=True, blank=True)
    create_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    type = models.CharField('Tipo de Operacion', max_length=1, choices=TYPE_CHOICES, default='V', )
    purchase = models.ForeignKey('buys.Purchase', on_delete=models.SET_NULL, null=True, blank=True)
    operation_date = models.DateField('Fecha de operacion', null=True, blank=True)
    distribution_mobil = models.ForeignKey('comercial.DistributionMobil', on_delete=models.SET_NULL, null=True,
                                           blank=True)
    order = models.ForeignKey('Order', on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class BallChange(models.Model):
    STATUS_CHOICES = (
        ('1', 'Corrosión excesiva'), ('2', 'Abolladuras'), ('3', 'Válvula pintada o con fugas de gas'), ('4', 'Otro'))
    id = models.AutoField(primary_key=True)
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    product = models.ForeignKey('Product', on_delete=models.SET_NULL, null=True, blank=True)
    order_detail = models.ForeignKey('OrderDetail', on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField('Estado', max_length=1, choices=STATUS_CHOICES, default='4', )
    create_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    observation = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class LoanAccount(models.Model):
    OPERATION_CHOICES = (('L', 'Prestado'), ('P', 'Pagado'),)
    id = models.AutoField(primary_key=True)
    operation = models.CharField('Tipo de operación', max_length=1,
                                 choices=OPERATION_CHOICES, default='L', )
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    price_unit = models.DecimalField('Precio unitario', max_digits=30, decimal_places=15, default=0)
    price_total = models.DecimalField('Precio total', max_digits=30, decimal_places=15, default=0)
    remaining_quantity = models.DecimalField('Cantidad restante', max_digits=10, decimal_places=2, default=0)
    remaining_price = models.DecimalField(
        'Precio restante', max_digits=30, decimal_places=15, default=0)
    remaining_price_total = models.DecimalField(
        'Precio total restante', max_digits=30, decimal_places=15, default=0)
    product = models.ForeignKey('Product', on_delete=models.SET_NULL, null=True, blank=True)
    client = models.ForeignKey('Client', verbose_name='Cliente', on_delete=models.SET_NULL, null=True, blank=True)
    order_detail = models.ForeignKey('OrderDetail', on_delete=models.SET_NULL, null=True, blank=True)
    loan_payment = models.ForeignKey('LoanPayment', on_delete=models.SET_NULL, null=True, blank=True)

    create_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        verbose_name = 'Registro de Prestamo'
        verbose_name_plural = 'Registros de Prestamo'

    def __str__(self):
        return str(self.id)


class Perceptron(models.Model):
    serial = models.CharField('Serie', max_length=5, null=True, blank=True)
    n_receipt = models.IntegerField('Numero de Comprobante', default=0)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE)
    client = models.ForeignKey('Client', verbose_name='Cliente',
                               on_delete=models.SET_NULL, null=True, blank=True)
    create_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    total_received = models.DecimalField('Total Percibido', max_digits=10, decimal_places=2, default=0)
    total_charged = models.DecimalField('Total Cobrado con Percepcion', max_digits=10, decimal_places=2, default=0)
    observation = models.CharField('Observacion', max_length=50, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class PerceptronDetail(models.Model):
    order_bill = models.ForeignKey('OrderBill', on_delete=models.SET_NULL, null=True, blank=True)
    payment_date = models.DateTimeField(auto_now_add=False, null=True, blank=True)
    total_no_perceptron = models.DecimalField('Total Cobrado sin Percepcion', max_digits=10, decimal_places=2,
                                              default=0)
    total_perceptron_received = models.DecimalField('Total Recibido', max_digits=10, decimal_places=2, default=0)
    charged_date = models.DateTimeField(auto_now_add=False, null=True, blank=True)
    total_perceptron = models.DecimalField('Total Cobrado con Percepcion', max_digits=10, decimal_places=2, default=0)
    sunat_status = models.CharField('Sunat Status', max_length=5, null=True, blank=True)
    sunat_description = models.CharField('Sunat descripcion', max_length=50, null=True, blank=True)
    sunat_enlace_pdf = models.CharField('Sunat Enlace Pdf', max_length=200, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class MoneyChange(models.Model):
    id = models.AutoField(primary_key=True)
    search_date = models.DateField('Fecha de busqueda', null=True, blank=True)
    sunat_date = models.DateField('Fecha de sunat', null=True, blank=True)
    sell = models.DecimalField('Venta', max_digits=10, decimal_places=4, default=0)
    buy = models.DecimalField('Compra', max_digits=10, decimal_places=4, default=0)

    def __str__(self):
        return str(self.id)


class Inventory(models.Model):
    id = models.AutoField(primary_key=True)
    start_date = models.DateTimeField('Fecha de inicio', null=True, blank=True)
    end_date = models.DateTimeField('Fecha de fin', null=True, blank=True)
    product_brand = models.ForeignKey('ProductBrand', on_delete=models.CASCADE)
    subsidiary = models.ForeignKey(Subsidiary, on_delete=models.SET_NULL, null=True, blank=True)
    subsidiary_store = models.ForeignKey(
        'SubsidiaryStore', verbose_name='Almacen Sucursal', on_delete=models.SET_NULL, null=True, blank=True)
    user = models.ForeignKey(User, verbose_name='Usuario', on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return str(self.id)


class PaymentFees(models.Model):
    id = models.AutoField(primary_key=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateField(null=True, blank=True)
    amount = models.DecimalField('Importe', max_digits=30, decimal_places=15, default=0)

    def __str__(self):
        return str(self.id)


class CreditNote(models.Model):
    STATUS_CHOICES = (('E', 'EMITIDA'), ('P', 'PENDIENTE'), ('A', 'ANULADA'),)
    id = models.AutoField(primary_key=True)
    serial = models.CharField('Numero de documento', max_length=200, null=True, blank=True)
    correlative = models.IntegerField('Numero de Comprobante', default=0)
    issue_date = models.DateField('Fecha de Emision', null=True, blank=True)
    purchase = models.ForeignKey('buys.Purchase', on_delete=models.SET_NULL, null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    motive = models.TextField('Motive', blank=True, null=True)
    status = models.CharField('Tipo de moneda', max_length=1, choices=STATUS_CHOICES, default='P')
    note_description = models.CharField('Sunat descripcion', max_length=500, null=True, blank=True)
    note_enlace_pdf = models.CharField('Sunat Enlace Pdf', max_length=500, null=True, blank=True)
    note_qr = models.CharField('Codigo QR', max_length=500, null=True, blank=True)
    note_hash = models.CharField('Codigo Hash', max_length=500, null=True, blank=True)
    note_total = models.DecimalField('Total Nota Credito', max_digits=30, decimal_places=6, default=0)

    def __str__(self):
        return str(self.serial)

    def get_credit_document(self):
        return f'{self.serial}-{self.correlative}'


class CreditNoteDetail(models.Model):
    id = models.AutoField(primary_key=True)
    code = models.CharField('Codigo', max_length=50, null=True, blank=True)
    description = models.CharField('Description', max_length=200, null=True, blank=True)
    quantity = models.DecimalField('Cantidad', max_digits=10, decimal_places=2, default=0)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, null=True, blank=True)
    price_unit = models.DecimalField('Precio unitario', max_digits=30, decimal_places=6, default=0)
    credit_note = models.ForeignKey(CreditNote, on_delete=models.CASCADE, null=True, blank=True)
    total = models.DecimalField('Total', max_digits=30, decimal_places=6, default=0)

    def __str__(self):
        return str(self.id)

    def multiply(self):
        return self.quantity * self.price_unit


class CreditNoteDetailSerial(models.Model):
    id = models.AutoField(primary_key=True)
    credit_note_detail = models.ForeignKey(CreditNoteDetail, on_delete=models.CASCADE, null=True, blank=True)
    product_serial = models.ForeignKey('sales.ProductSerial', on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return str(self.id)
