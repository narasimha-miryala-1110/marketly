# Marketly agent notes

Marketly is a local Django marketplace with buyer, seller, and owner roles. Read `README.md` for the full from-scratch setup.

## Run locally

```bash
cd /Users/venkatanarasimharaomiryala/Desktop/PROJECTS/marketplace
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_catalog
python manage.py runserver 127.0.0.1:8000
```

The site is at http://127.0.0.1:8000. On this Mac, Desktop paths can fail under sandboxing; run shell commands from `/tmp` with full permissions when that happens.

## Stack

- Django 5.2, django-allauth, SQLite, Pillow, Stripe test checkout
- Custom user model: `shop.User`, login by email
- Roles: `buyer`, `seller`, `owner`
- Product flow: seller submits `pending` → owner publishes, rejects, or overwrites price

## Auth

- Email + password through allauth
- Signup and password reset require a 6-digit OTP
- If `EMAIL_HOST` is empty, the OTP is printed in the `runserver` terminal
- After OTP, a new user must choose a role at `/choose-role/`
- Google sign-in is present in settings and currently disabled (`GOOGLE_AUTH_ENABLED = False`)
- One browser session can keep several signed-in accounts. Login adds the new account, switch changes the active account, logout removes only the current account

## Working rules

- Do not recreate demo accounts. Users sign up with real emails.
- `.env` is currently tracked for local placeholders. Do not add live Stripe, SMTP, or Google secrets to the public repo.
- Keep `.venv/`, `db.sqlite3`, and `media/` out of git.
- After UI changes, verify the affected pages in the browser.
- Run `python manage.py test shop` after auth, cart, checkout, or approval changes.

## Main paths

- `/` shop feed
- `/accounts/signup/`, `/accounts/login/`
- `/choose-role/`
- `/seller/` seller listings
- `/owner/` and `/owner/pending/` owner review
- `/cart/`, `/checkout/`, `/orders/` buyer checkout
