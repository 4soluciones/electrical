from django.contrib import admin

from .models import Transfer, TransferDetail, TransferDetailSerial


class TransferDetailSerialInline(admin.TabularInline):
    model = TransferDetailSerial
    extra = 0
    readonly_fields = ('serial_number',)


class TransferDetailInline(admin.TabularInline):
    model = TransferDetail
    extra = 0


@admin.register(Transfer)
class TransferAdmin(admin.ModelAdmin):
    list_display = ('display_number', 'date', 'origin_store', 'destination_store',
                    'status', 'user', 'created_at')
    list_filter = ('status', 'serie', 'date', 'origin_store', 'destination_store')
    search_fields = ('serie', 'observation', 'details__product__name')
    inlines = (TransferDetailInline,)


@admin.register(TransferDetail)
class TransferDetailAdmin(admin.ModelAdmin):
    list_display = ('transfer', 'product', 'unit', 'quantity', 'price_unit')
    search_fields = ('transfer__serie', 'product__name', 'product__code')
    inlines = (TransferDetailSerialInline,)
