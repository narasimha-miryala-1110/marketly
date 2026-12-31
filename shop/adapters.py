from django.contrib import messages
from django.contrib.auth import login as django_login

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .accounts import collect_account_ids, next_signed_in_user, store_account_ids


class AccountAdapter(DefaultAccountAdapter):
    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        user.full_name = request.POST.get("full_name", "")
        if commit:
            user.save()
        return user

    def login(self, request, user):
        previous_ids = collect_account_ids(request)
        super().login(request, user)
        store_account_ids(request, previous_ids + [user.pk])

    def logout(self, request):
        current_id = request.user.pk if request.user.is_authenticated else None
        remaining_ids = [pk for pk in collect_account_ids(request) if pk != current_id]
        signed_out_email = request.user.email if request.user.is_authenticated else ""
        super().logout(request)
        next_user = next_signed_in_user(remaining_ids)
        if not next_user:
            return
        if not hasattr(next_user, "backend"):
            next_user.backend = "allauth.account.auth_backends.AuthenticationBackend"
        django_login(request, next_user)
        store_account_ids(request, remaining_ids)
        storage = messages.get_messages(request)
        kept = [message for message in storage if str(message) != "You have signed out."]
        storage.used = True
        for message in kept:
            messages.add_message(request, message.level, message.message, extra_tags=message.tags)
        if signed_out_email:
            messages.success(
                request,
                f"Signed out {signed_out_email}. Still signed in as {next_user.email}.",
            )


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        user.full_name = data.get("name") or ""
        if sociallogin.account.provider == "google":
            user.google_id = sociallogin.account.uid
        return user

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        if sociallogin.account.provider == "google" and sociallogin.account.uid:
            user.google_id = sociallogin.account.uid
            user.save(update_fields=["google_id"])
        return user
