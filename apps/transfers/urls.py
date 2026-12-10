from django.urls import path

from .views import (
    api_next_number, api_products, api_serial_lookup, api_serials, transfer_confirm,
    transfer_create, transfer_delete, transfer_detail, transfer_list,
)

app_name = 'transfers'

urlpatterns = [
    path('', transfer_list, name='transfer_list'),
    path('nuevo/', transfer_create, name='transfer_create'),
    path('<int:pk>/', transfer_detail, name='transfer_detail'),
    path('<int:pk>/confirmar/', transfer_confirm, name='transfer_confirm'),
    path('<int:pk>/eliminar/', transfer_delete, name='transfer_delete'),
    path('api/products/', api_products, name='api_products'),
    path('api/serials/', api_serials, name='api_serials'),
    path('api/serial-lookup/', api_serial_lookup, name='api_serial_lookup'),
    path('api/next-number/', api_next_number, name='api_next_number'),
]
