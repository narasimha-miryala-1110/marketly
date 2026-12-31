# Marketly

Local three-role marketplace. Sellers list products, the owner approves or overwrites the price, and buyers search, cart, and check out.

Figma screens: https://www.figma.com/design/zhFnzgcTAz9rXivJY32OH3

## Run locally

```bash
cd /Users/venkatanarasimharaomiryala/Desktop/PROJECTS/marketplace
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_catalog
python manage.py runserver
```

Open http://127.0.0.1:8000

Sign up with your own email, verify the OTP, then choose Buyer, Seller, or Owner.

You can keep more than one account signed in on the same browser. Use **Add account** to sign in as another user, **Switch account** to change the active user, and **Sign out** to leave only the current account. Signing out one account does not sign out the others.

## Email OTP

Signup and forgot-password both use a 6-digit one-time code.

To deliver the code to a real inbox, set `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` in `.env`. If `EMAIL_HOST` is empty, the OTP is printed in the terminal running `runserver`.

After signup, the user verifies the OTP, then chooses Buyer, Seller, or Owner. Google sign-in is left for later.

## Stripe test checkout

Add `STRIPE_SECRET_KEY` and `STRIPE_PUBLISHABLE_KEY` to `.env`. Use test card `4242 4242 4242 4242`.
