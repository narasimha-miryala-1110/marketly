import re
from decimal import Decimal

from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client, TestCase
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Order, OrderItem, Product, User
from shop.views import _fulfill_order


def mark_verified(user):
    EmailAddress.objects.update_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )


def otp_from_outbox():
    match = re.search(r"\b(\d{6})\b", mail.outbox[-1].body)
    if not match:
        raise AssertionError(f"No OTP found in email: {mail.outbox[-1].body}")
    return match.group(1)


class MarketlyTestCase(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            "owner@test.local", "OwnerPass123!", role=User.Role.OWNER, full_name="Owner"
        )
        self.seller = User.objects.create_user(
            "seller@test.local", "SellerPass123!", role=User.Role.SELLER, full_name="Seller"
        )
        self.buyer = User.objects.create_user(
            "buyer@test.local", "BuyerPass123!", role=User.Role.BUYER, full_name="Buyer"
        )
        mark_verified(self.owner)
        mark_verified(self.seller)
        mark_verified(self.buyer)
        self.category = Category.objects.create(name="Home")
        self.live = Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Live Lamp",
            description="A published lamp",
            proposed_price=Decimal("20.00"),
            live_price=Decimal("25.00"),
            stock=3,
            status=Product.Status.PUBLISHED,
        )
        self.pending = Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Pending Table",
            description="Waiting for owner",
            proposed_price=Decimal("80.00"),
            stock=2,
            status=Product.Status.PENDING,
        )
        Cart.objects.create(buyer=self.buyer)

    def login(self, user, password):
        return self.client.login(username=user.email, password=password)


class StorefrontTests(MarketlyTestCase):
    def test_feed_hides_pending_products(self):
        response = self.client.get(reverse("shop:home"))
        self.assertContains(response, "Live Lamp")
        self.assertNotContains(response, "Pending Table")

    def test_search_and_category_filter(self):
        response = self.client.get(reverse("shop:home"), {"q": "lamp", "category": "home"})
        self.assertContains(response, "Live Lamp")
        response = self.client.get(reverse("shop:home"), {"q": "table"})
        self.assertNotContains(response, "Live Lamp")

    def test_pending_product_detail_is_hidden(self):
        response = self.client.get(reverse("shop:product_detail", args=[self.pending.pk]))
        self.assertEqual(response.status_code, 404)


class AuthAndRoleTests(MarketlyTestCase):
    def test_signup_requires_role_before_store_use(self):
        response = self.client.post(
            reverse("account_signup"),
            {
                "email": "new@test.local",
                "full_name": "New Buyer",
                "password1": "BuyerPass123!",
                "password2": "BuyerPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("account_email_verification_sent"))
        user = User.objects.get(email="new@test.local")
        self.assertEqual(user.role, "")
        self.assertEqual(user.full_name, "New Buyer")
        self.assertFalse(EmailAddress.objects.get(user=user).verified)
        blocked = self.client.get(reverse("shop:choose_role"))
        self.assertEqual(blocked.status_code, 302)
        self.assertIn(reverse("account_login"), blocked.url)
        verify = self.client.post(
            reverse("account_email_verification_sent"),
            {"code": otp_from_outbox(), "action": "verify"},
        )
        self.assertEqual(verify.status_code, 302)
        self.assertTrue(EmailAddress.objects.get(user=user).verified)
        home = self.client.get(reverse("shop:home"))
        self.assertEqual(home.status_code, 302)
        self.assertEqual(home.url, reverse("shop:choose_role"))

    def test_can_choose_owner_role_during_signup(self):
        user = User.objects.create_user("roleless@test.local", "BuyerPass123!")
        self.login(user, "BuyerPass123!")
        page = self.client.get(reverse("shop:choose_role"))
        self.assertContains(page, "Owner")
        response = self.client.post(reverse("shop:choose_role"), {"role": "owner"})
        user.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(user.role, User.Role.OWNER)
        self.assertTrue(user.is_staff)
        dashboard = self.client.get(reverse("shop:owner_dashboard"))
        self.assertEqual(dashboard.status_code, 200)

    def test_buyer_cannot_open_owner_or_seller_pages(self):
        self.login(self.buyer, "BuyerPass123!")
        self.assertEqual(self.client.get(reverse("shop:owner_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("shop:seller_dashboard")).status_code, 403)

    def test_seller_cannot_approve_products(self):
        self.login(self.seller, "SellerPass123!")
        response = self.client.post(
            reverse("shop:owner_approve", args=[self.pending.pk]),
            {"live_price": "90.00"},
        )
        self.assertEqual(response.status_code, 403)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Product.Status.PENDING)

    def test_login_error_is_shown(self):
        response = self.client.post(
            reverse("account_login"),
            {"login": self.buyer.email, "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "password")

    def test_unverified_login_requires_otp(self):
        user = User.objects.create_user("pending@test.local", "BuyerPass123!")
        EmailAddress.objects.create(user=user, email=user.email, verified=False, primary=True)
        response = self.client.post(
            reverse("account_login"),
            {"login": user.email, "password": "BuyerPass123!"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("account_email_verification_sent"))
        self.assertTrue(mail.outbox)

    def test_password_reset_uses_otp(self):
        response = self.client.post(
            reverse("account_reset_password"),
            {"email": self.buyer.email},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("account_confirm_password_reset_code"))
        code_page = self.client.post(
            reverse("account_confirm_password_reset_code"),
            {"code": otp_from_outbox()},
        )
        self.assertEqual(code_page.status_code, 302)
        reset = self.client.post(
            reverse("account_complete_password_reset"),
            {"password1": "NewBuyerPass123!", "password2": "NewBuyerPass123!"},
        )
        self.assertEqual(reset.status_code, 302)
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.check_password("NewBuyerPass123!"))


class SellerOwnerFlowTests(MarketlyTestCase):
    def test_seller_listing_stays_pending_until_owner_publishes(self):
        self.login(self.seller, "SellerPass123!")
        response = self.client.post(
            reverse("shop:seller_product_create"),
            {
                "title": "New Chair",
                "category": self.category.pk,
                "description": "Oak chair",
                "proposed_price": "40.00",
                "stock": 4,
            },
        )
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(title="New Chair")
        self.assertEqual(product.status, Product.Status.PENDING)
        self.assertIsNone(product.live_price)
        feed = self.client.get(reverse("shop:home"))
        self.assertNotContains(feed, "New Chair")

    def test_owner_can_overwrite_price_and_publish(self):
        self.login(self.owner, "OwnerPass123!")
        response = self.client.post(
            reverse("shop:owner_approve", args=[self.pending.pk]),
            {"live_price": "95.00"},
        )
        self.assertEqual(response.status_code, 302)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Product.Status.PUBLISHED)
        self.assertEqual(self.pending.live_price, Decimal("95.00"))
        self.assertEqual(self.pending.proposed_price, Decimal("80.00"))

    def test_owner_cannot_approve_already_published_product(self):
        self.login(self.owner, "OwnerPass123!")
        response = self.client.post(
            reverse("shop:owner_approve", args=[self.live.pk]),
            {"live_price": "1.00"},
        )
        self.live.refresh_from_db()
        self.assertEqual(self.live.live_price, Decimal("25.00"))
        self.assertEqual(response.status_code, 404)

    def test_owner_reject_keeps_product_off_feed(self):
        self.login(self.owner, "OwnerPass123!")
        self.client.post(reverse("shop:owner_reject", args=[self.pending.pk]))
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Product.Status.REJECTED)
        feed = self.client.get(reverse("shop:home"))
        self.assertNotContains(feed, reverse("shop:product_detail", args=[self.pending.pk]))


class CartAndCheckoutTests(MarketlyTestCase):
    def test_buyer_can_add_to_cart(self):
        self.login(self.buyer, "BuyerPass123!")
        response = self.client.post(reverse("shop:cart_add", args=[self.live.pk]))
        self.assertEqual(response.status_code, 302)
        cart = Cart.objects.get(buyer=self.buyer)
        self.assertEqual(cart.items.get().quantity, 1)
        page = self.client.get(reverse("shop:cart"))
        self.assertContains(page, "Live Lamp")
        self.assertContains(page, "25.00")

    def test_unpublished_product_cannot_be_checked_out(self):
        self.login(self.buyer, "BuyerPass123!")
        self.client.post(reverse("shop:cart_add", args=[self.live.pk]))
        self.live.status = Product.Status.UNPUBLISHED
        self.live.save(update_fields=["status"])
        response = self.client.get(reverse("shop:checkout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.count(), 0)

    def test_checkout_without_stripe_keys_shows_setup_message(self):
        self.login(self.buyer, "BuyerPass123!")
        self.client.post(reverse("shop:cart_add", args=[self.live.pk]))
        response = self.client.get(reverse("shop:checkout"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Stripe test keys are missing")

    def test_fulfill_order_decrements_stock_and_clears_cart(self):
        cart = Cart.objects.get(buyer=self.buyer)
        CartItem.objects.create(cart=cart, product=self.live, quantity=2)
        order = Order.objects.create(buyer=self.buyer, total=Decimal("50.00"))
        OrderItem.objects.create(
            order=order,
            product=self.live,
            seller=self.seller,
            title=self.live.title,
            unit_price=self.live.live_price,
            quantity=2,
        )
        _fulfill_order(order)
        self.live.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(self.live.stock, 1)
        self.assertEqual(cart.items.count(), 0)

    def test_fulfill_order_does_not_partially_decrement_when_stock_is_short(self):
        other = Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Second Item",
            description="Second",
            proposed_price=Decimal("10.00"),
            live_price=Decimal("10.00"),
            stock=5,
            status=Product.Status.PUBLISHED,
        )
        order = Order.objects.create(buyer=self.buyer, total=Decimal("60.00"))
        OrderItem.objects.create(
            order=order,
            product=other,
            seller=self.seller,
            title=other.title,
            unit_price=other.live_price,
            quantity=1,
        )
        OrderItem.objects.create(
            order=order,
            product=self.live,
            seller=self.seller,
            title=self.live.title,
            unit_price=self.live.live_price,
            quantity=9,
        )
        _fulfill_order(order)
        other.refresh_from_db()
        self.live.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(other.stock, 5)
        self.assertEqual(self.live.stock, 3)


class SessionIsolationTests(MarketlyTestCase):
    def login_with_password(self, client, user, password):
        return client.post(
            reverse("account_login"),
            {"login": user.email, "password": password},
        )

    def test_logout_on_one_browser_does_not_sign_out_another_user(self):
        seller_client = Client()
        buyer_client = Client()
        self.login_with_password(seller_client, self.seller, "SellerPass123!")
        self.login_with_password(buyer_client, self.buyer, "BuyerPass123!")
        self.assertEqual(seller_client.get(reverse("shop:seller_dashboard")).status_code, 200)
        logout = buyer_client.post(reverse("account_logout"))
        self.assertEqual(logout.status_code, 302)
        self.assertEqual(seller_client.get(reverse("shop:seller_dashboard")).status_code, 200)
        self.assertFalse(buyer_client.session.get("_auth_user_id"))

    def test_second_login_keeps_the_first_account_signed_in(self):
        self.login_with_password(self.client, self.seller, "SellerPass123!")
        login_page = self.client.get(reverse("account_login"))
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, "stays signed in")
        added = self.login_with_password(self.client, self.owner, "OwnerPass123!")
        self.assertEqual(added.status_code, 302)
        owner_page = self.client.get(reverse("shop:owner_dashboard"))
        self.assertEqual(owner_page.status_code, 200)
        self.assertContains(owner_page, self.seller.email)
        self.assertEqual(self.client.get(reverse("shop:seller_dashboard")).status_code, 403)

    def test_signing_out_current_account_restores_the_other_signed_in_user(self):
        self.login_with_password(self.client, self.seller, "SellerPass123!")
        self.login_with_password(self.client, self.owner, "OwnerPass123!")
        logout = self.client.post(reverse("account_logout"), follow=True)
        self.assertEqual(logout.status_code, 200)
        self.assertContains(logout, f"Still signed in as {self.seller.email}")
        self.assertNotContains(logout, "You have signed out.")
        seller_page = self.client.get(reverse("shop:seller_dashboard"))
        self.assertEqual(seller_page.status_code, 200)
        self.assertContains(seller_page, self.seller.email)

    def test_switch_account_only_allows_already_signed_in_users(self):
        self.login_with_password(self.client, self.seller, "SellerPass123!")
        blocked = self.client.post(reverse("shop:switch_account", args=[self.owner.pk]))
        self.assertEqual(blocked.status_code, 403)
        self.login_with_password(self.client, self.owner, "OwnerPass123!")
        switched = self.client.post(reverse("shop:switch_account", args=[self.seller.pk]))
        self.assertEqual(switched.status_code, 302)
        self.assertEqual(self.client.get(reverse("shop:seller_dashboard")).status_code, 200)
