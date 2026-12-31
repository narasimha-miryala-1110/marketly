from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.home, name="home"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("after-login/", views.post_login, name="post_login"),
    path("accounts/switch/<int:pk>/", views.switch_account, name="switch_account"),
    path("choose-role/", views.choose_role, name="choose_role"),
    path("cart/", views.cart_detail, name="cart"),
    path("cart/add/<int:pk>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:pk>/", views.cart_update, name="cart_update"),
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/success/", views.checkout_success, name="checkout_success"),
    path("checkout/cancel/", views.checkout_cancel, name="checkout_cancel"),
    path("orders/", views.order_list, name="orders"),
    path("seller/", views.seller_dashboard, name="seller_dashboard"),
    path("seller/products/new/", views.seller_product_create, name="seller_product_create"),
    path("seller/products/<int:pk>/edit/", views.seller_product_edit, name="seller_product_edit"),
    path("owner/", views.owner_dashboard, name="owner_dashboard"),
    path("owner/pending/", views.owner_pending, name="owner_pending"),
    path("owner/products/<int:pk>/approve/", views.owner_approve, name="owner_approve"),
    path("owner/products/<int:pk>/reject/", views.owner_reject, name="owner_reject"),
    path("owner/products/<int:pk>/unpublish/", views.owner_unpublish, name="owner_unpublish"),
    path("owner/products/<int:pk>/price/", views.owner_update_price, name="owner_update_price"),
    path("stripe/webhook/", views.stripe_webhook, name="stripe_webhook"),
]
