from django.shortcuts import redirect
from django.urls import reverse


class RequireRoleMiddleware:
    exempt_prefixes = (
        "/accounts/",
        "/admin/",
        "/choose-role/",
        "/static/",
        "/media/",
        "/stripe/webhook/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user
            and user.is_authenticated
            and not user.role
            and not request.path.startswith(self.exempt_prefixes)
        ):
            return redirect(reverse("shop:choose_role"))
        return self.get_response(request)
