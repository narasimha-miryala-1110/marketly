from django.conf import settings

from .accounts import signed_in_users
from .models import Cart


def storefront(request):
    cart_count = 0
    if request.user.is_authenticated and request.user.role == "buyer":
        cart = Cart.objects.filter(buyer=request.user).first()
        if cart:
            cart_count = cart.item_count
    accounts = signed_in_users(request) if request.user.is_authenticated else []
    return {
        "cart_count": cart_count,
        "google_auth_enabled": settings.GOOGLE_AUTH_ENABLED,
        "email_otp_console": settings.DEBUG and settings.EMAIL_OTP_CONSOLE,
        "stripe_enabled": bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_PUBLISHABLE_KEY),
        "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
        "signed_in_accounts": accounts,
        "other_signed_in_accounts": [account for account in accounts if account.pk != request.user.pk],
    }
