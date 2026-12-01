from django.urls import path
from django.contrib.auth.decorators import login_required
from apps.buys.views import *
from apps.buys.views_PDF import print_requirement
from apps.buys.views_return_guide import (
    return_guide_list,
    return_guide_form,
    search_products_return_guide,
    save_return_guide,
    print_return_guide,
)

urlpatterns = [
    path('', login_required(Home.as_view()), name='home'),
    path('purchase_form/', purchase_form, name='purchase_form'),
    path('save_purchase/', save_purchase, name='save_purchase'),

    # COMPRAS NORMALES
    path('get_purchase_list/', get_purchase_list, name='get_purchase_list'),
    path('get_purchase_annular_list/', get_purchase_annular_list, name='get_purchase_annular_list'),
    path('get_purchase_store_list/', get_purchase_store_list, name='get_purchase_store_list'),
    path('get_detail_purchase_store/', get_detail_purchase_store, name='get_detail_purchase_store'),
    path('get_details_by_purchase/', get_detail_by_purchase, name='get_details_by_purchase'),

    # path('get_requirement_programming/', get_requirement_programming, name='get_requirement_programming'),
    # path('get_programming_invoice/', get_programming_invoice, name='get_programming_invoice'),
    path('save_detail_purchase_store/', save_detail_purchase_store, name='save_detail_purchase_store'),
    path('get_products_serial_purchase/', get_products_serial_purchase, name='get_products_serial_purchase'),
    path('get_serials_by_detail/', get_serials_by_detail, name='get_serials_by_detail'),
    path('save_serial_purchase/', save_serial_purchase, name='save_serial_purchase'),
    path('update_serial_purchase/', update_serial_purchase, name='update_serial_purchase'),
    # path('get_units_by_product/', get_units_by_product, name='get_units_by_product'),
    # path('get_scop_truck/', get_scop_truck, name='get_scop_truck'),
    # path('save_programming_invoice/', save_programming_invoice, name='save_programming_invoice'),
    # path('save_detail_requirement_store/', save_detail_requirement_store, name='save_detail_requirement_store'),
    # path('get_expense_programming/', get_expense_programming, name='get_expense_programming'),
    # path('save_programming_fuel/', save_programming_fuel, name='save_programming_fuel'),
    # path('get_approve_detail_requirement/', get_approve_detail_requirement, name='get_approve_detail_requirement'),
    # path('update_details_requirement_store/', update_details_requirement_store,
    #      name='update_details_requirement_store'),
    path('update_state_annular_purchase/', update_state_annular_purchase, name='update_state_annular_purchase'),
    # path('get_products_by_requirement/', get_products_by_requirement, name='get_products_by_requirement'),
    # path('get_list_requirement_stock/', get_list_requirement_stock, name='get_list_requirement_stock'),
    # path('get_requirement_balance/', get_requirement_balance, name='get_requirement_balance'),
    # path('get_programming_by_truck_and_dates/', get_programming_by_truck_and_dates,
    #      name='get_programming_by_truck_and_dates'),
    # path('get_report_kardex_glp/', get_report_kardex_glp, name='get_report_kardex_glp'),
    path('get_rateroutes_programming/', get_rateroutes_programming, name='get_rateroutes_programming'),
    # path('SalesList/<int:pk>/', SalesList, name='SalesList'),
    # path('kardex_glp_pdf/<str:date_initial>/<str:date_final>/', kardex_glp_pdf, name='kardex_glp_pdf'),
    # path('kardex_glp_pdf/', kardex_glp_pdf, name='kardex_glp_pdf'),
    # requerimientos GLP
    path('requirement_buy_create/', requirement_buy_create, name='requirement_buy_create'),
    path('create_requirement_view/', login_required(create_requirement_view), name='create_requirement_view'),
    path('save_requirement/', login_required(save_requirement), name='save_requirement'),
    path('requirement_buy_save/', requirement_buy_save, name='requirement_buy_save'),
    path('requirement_buy_list/', login_required(get_requeriments_buys_list), name='requirement_buy_list'),
    path('get_requirements_buys_list_approved/', get_requirements_buys_list_approved,
         name='get_requirements_buys_list_approved'),
    # path('save_programming_buys/', save_programming_buys, name='save_programming_buys'),
    # path('get_units_product/', get_units_product, name='get_units_product'),
    path('buy_list/', get_buy_list, name='buy_list'),
    path('buy_return/', get_buy_return, name='buy_return'),
    path('return_guide/', login_required(return_guide_list), name='return_guide_list'),
    path('return_guide/new/', login_required(return_guide_form), name='return_guide'),
    path('return_guide/search_products/', login_required(search_products_return_guide),
         name='search_products_return_guide'),
    path('return_guide/save/', login_required(save_return_guide), name='save_return_guide'),
    path('return_guide/pdf/<int:pk>/', login_required(print_return_guide), name='print_return_guide'),
    path('report_buy_return/', get_report_buy_return, name='report_buy_return'),
    path('save_purchase_return/', save_purchase_return, name='save_purchase_return'),
    path('search_products_for_return/', search_products_for_return, name='search_products_for_return'),
    path('new_provider/', new_provider, name='new_provider'),
    path('get_sunat/', get_sunat, name='get_sunat'),
    path('save_provider/', save_provider, name='save_provider'),

    # ReportLab
    path('print_requirement/<int:pk>/', print_requirement, name='print_requirement'),

    path('get_product_by_criteria_table/', login_required(get_product_by_criteria_table),
         name='get_product_by_criteria_table'),

    path('get_provider_by_ruc/', login_required(get_provider_by_ruc), name='get_provider_by_ruc'),
    path('get_type_change/', login_required(get_type_change), name='get_type_change'),

    # Update purchase
    path('update_purchase/<int:pk>/', update_purchase, name='update_purchase'),
    path('save_update_purchase/', login_required(save_update_purchase), name='save_update_purchase'),
    path('delete_item_product_buy/', login_required(delete_item_product_buy), name='delete_item_product_buy'),
    path('delete_item_due/', login_required(delete_item_due), name='delete_item_due'),

    # Find Product Code Bar
    path('get_product_by_code_bar/', login_required(get_product_by_code_bar), name='get_product_by_code_bar'),

    # Check Purchase
    path('check_purchase/', login_required(check_purchase), name='check_purchase'),
    path('check_serial/', login_required(check_serial), name='check_serial'),
]
