# Marketly

Local three-role marketplace. Sellers list products, the owner reviews and can overwrite the price, and buyers search, cart, and check out.

GitHub: https://github.com/narasimha-miryala-1110/marketly

Figma screens: https://www.figma.com/design/zhFnzgcTAz9rXivJY32OH3

## What you need

- Python 3.12
- `pip`
- Git

On macOS with Homebrew:

```bash
brew install python@3.12 git
```

## Start the project from scratch

### 1. Clone the repository

```bash
git clone https://github.com/narasimha-miryala-1110/marketly.git
cd marketly
```

If the project is already on your machine, open that folder instead:

```bash
cd /Users/venkatanarasimharaomiryala/Desktop/PROJECTS/marketplace
```

### 2. Create and activate a virtual environment

macOS / Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Confirm the environment file

This repo includes `.env` for local development. Django reads it on startup.

If `.env` is missing, create it from the example:

```bash
cp .env.example .env
```

Keep real Stripe, SMTP, and Google secrets out of a public copy of `.env`. The committed file is only for local placeholders.

### 5. Create the database

```bash
python manage.py migrate
```

### 6. Load the default categories

```bash
python manage.py seed_catalog
```

This creates Home, Electronics, Fashion, and Grocery. It does not create demo users or products.

### 7. Start the server

```bash
python manage.py runserver 127.0.0.1:8000
```

Leave this terminal open. Open http://127.0.0.1:8000 in the browser.

### 8. Create accounts and use the site

1. Click **Register**.
2. Enter full name, email, and password.
3. Copy the 6-digit OTP from the `runserver` terminal. Local mode prints the code because `EMAIL_HOST` is empty.
4. Enter the OTP on the verification page.
5. Choose **Buyer**, **Seller**, or **Owner**.
6. Repeat signup for the other roles if you want to test the full flow.

Typical first flow:

1. Sign up as a seller and list a product with a proposed price.
2. Sign up as an owner, open **Approvals**, set the live price, and publish.
3. Sign up as a buyer, search the feed, add the product to the cart, and check out.

You can keep more than one account signed in on the same browser. Use **Add account** to sign in as another user, **Switch account** to change the active user, and **Sign out** to leave only the current account.

## Email OTP

Signup and forgot-password both use a 6-digit one-time code. The code expires in 10 minutes.

To send the code to a real inbox, set these values in `.env`:

```bash
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=1
DEFAULT_FROM_EMAIL=Marketly <noreply@market.local>
```

If `EMAIL_HOST` is empty, Marketly prints the OTP in the terminal running `runserver`.

Google sign-in is turned off for now.

## Stripe test checkout

Checkout works after you add Stripe test keys to `.env`:

```bash
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
```

Use test card `4242 4242 4242 4242`, any future expiry, and any CVC.

If the keys are empty, checkout shows a setup message instead of charging a card.

## Run the tests

```bash
python manage.py test shop
```

## Stop the server

In the `runserver` terminal, press `Ctrl+C`.

## Useful URLs

- Shop: http://127.0.0.1:8000/
- Sign in: http://127.0.0.1:8000/accounts/login/
- Register: http://127.0.0.1:8000/accounts/signup/
- Seller dashboard: http://127.0.0.1:8000/seller/
- Owner dashboard: http://127.0.0.1:8000/owner/
- Owner approvals: http://127.0.0.1:8000/owner/pending/
