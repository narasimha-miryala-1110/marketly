from .models import User

ACCOUNTS_SESSION_KEY = "marketly_account_ids"


def collect_account_ids(request):
    ids = []
    for value in request.session.get(ACCOUNTS_SESSION_KEY, []):
        try:
            pk = int(value)
        except (TypeError, ValueError):
            continue
        if pk not in ids:
            ids.append(pk)
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False) and user.pk not in ids:
        ids.append(user.pk)
    return ids


def store_account_ids(request, ids):
    cleaned = []
    for pk in ids:
        if pk not in cleaned:
            cleaned.append(pk)
    request.session[ACCOUNTS_SESSION_KEY] = cleaned
    request.session.modified = True
    return cleaned


def signed_in_users(request):
    ids = collect_account_ids(request)
    users = {user.pk: user for user in User.objects.filter(pk__in=ids, is_active=True)}
    return [users[pk] for pk in ids if pk in users]


def next_signed_in_user(account_ids):
    users = {user.pk: user for user in User.objects.filter(pk__in=account_ids, is_active=True)}
    for pk in reversed(account_ids):
        user = users.get(pk)
        if user:
            return user
    return None
