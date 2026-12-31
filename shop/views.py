from decimal import Decimal

import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .accounts import collect_account_ids
from .decorators import role_required
from .forms import ProductForm, ReviewProductForm, RoleForm
from .models import Cart, CartItem, Category, Order, OrderItem, Product, User


def _cart_for(user):
    cart, _ = Cart.objects.get_or_create(buyer=user)
    return cart


def _unavailable_cart_titles(cart):
    titles = []
    for item in cart.items.select_related("product"):
        if not item.product.is_available or item.quantity > item.product.stock:
            titles.append(item.product.title)
            item.delete()
    return titles


def home(request):
    products = Product.objects.filter(status=Product.Status.PUBLISHED).select_related("seller", "category")
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    if query:
        products = products.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if category_slug:
        products = products.filter(category__slug=category_slug)
    if max_price:
        try:
            products = products.filter(live_price__lte=Decimal(max_price))
        except Exception:
            pass
    return render(
        request,
        "shop/home.html",
        {
            "products": products,
            "categories": Category.objects.all(),
            "query": query,
            "category_slug": category_slug,
            "max_price": max_price,
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("seller", "category"),
        pk=pk,
        status=Product.Status.PUBLISHED,
    )
    return render(request, "shop/product_detail.html", {"product": product})


@login_required
@require_POST
def switch_account(request, pk):
    if pk not in collect_account_ids(request):
        return render(request, "shop/forbidden.html", status=403)
    user = get_object_or_404(User, pk=pk, is_active=True)
    from allauth.account.adapter import get_adapter

    get_adapter(request).login(request, user)
    messages.success(request, f"Switched to {user.email}.")
    return redirect("shop:post_login")


@login_required
def post_login(request):
    if not request.user.role:
        return redirect("shop:choose_role")
    if request.user.role == User.Role.SELLER:
        return redirect("shop:seller_dashboard")
    if request.user.role == User.Role.OWNER:
        return redirect("shop:owner_dashboard")
    return redirect("shop:home")


@login_required
def choose_role(request):
    if request.user.role:
        return redirect("shop:post_login")
    form = RoleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        request.user.role = form.cleaned_data["role"]
        update_fields = ["role"]
        if request.user.role == User.Role.OWNER:
            request.user.is_staff = True
            update_fields.append("is_staff")
        request.user.save(update_fields=update_fields)
        if request.user.role == User.Role.BUYER:
            Cart.objects.get_or_create(buyer=request.user)
        messages.success(request, f"You are signed in as a {request.user.get_role_display().lower()}.")
        return redirect("shop:post_login")
    return render(request, "shop/choose_role.html", {"form": form})


@role_required(User.Role.BUYER)
def cart_detail(request):
    cart = _cart_for(request.user)
    removed = _unavailable_cart_titles(cart)
    if removed:
        messages.error(request, "Removed unavailable items: " + ", ".join(removed))
    items = cart.items.select_related("product")
    return render(request, "shop/cart.html", {"cart": cart, "items": items})


@role_required(User.Role.BUYER)
@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.Status.PUBLISHED)
    if product.stock < 1:
        messages.error(request, "This product is out of stock.")
        return redirect("shop:product_detail", pk=pk)
    cart = _cart_for(request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        if item.quantity + 1 > product.stock:
            messages.error(request, "Not enough stock for that quantity.")
            return redirect("shop:cart")
        item.quantity += 1
        item.save(update_fields=["quantity"])
    messages.success(request, f"Added {product.title} to your cart.")
    return redirect("shop:cart")


@role_required(User.Role.BUYER)
@require_POST
def cart_update(request, pk):
    item = get_object_or_404(CartItem, pk=pk, cart__buyer=request.user)
    try:
        quantity = int(request.POST.get("quantity", "1"))
    except ValueError:
        return HttpResponseBadRequest("Invalid quantity")
    if quantity < 1:
        item.delete()
    elif not item.product.is_available:
        item.delete()
        messages.error(request, f"{item.product.title} is no longer available.")
    elif quantity > item.product.stock:
        messages.error(request, "Not enough stock for that quantity.")
    else:
        item.quantity = quantity
        item.save(update_fields=["quantity"])
    return redirect("shop:cart")


@role_required(User.Role.BUYER)
def checkout(request):
    cart = _cart_for(request.user)
    removed = _unavailable_cart_titles(cart)
    if removed:
        messages.error(request, "Some items are no longer available: " + ", ".join(removed))
        return redirect("shop:cart")
    items = list(cart.items.select_related("product"))
    if not items:
        messages.error(request, "Your cart is empty.")
        return redirect("shop:cart")
    if not settings.STRIPE_SECRET_KEY:
        return render(request, "shop/checkout.html", {"cart": cart, "items": items, "stripe_missing": True})
    if request.method == "POST":
        stripe.api_key = settings.STRIPE_SECRET_KEY
        order = Order.objects.create(buyer=request.user, total=cart.total)
        for item in items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                seller=item.product.seller,
                title=item.product.title,
                unit_price=item.product.price,
                quantity=item.quantity,
            )
        try:
            session = stripe.checkout.Session.create(
                mode="payment",
                success_url=request.build_absolute_uri(reverse("shop:checkout_success")) + "?session_id={CHECKOUT_SESSION_ID}",
                cancel_url=request.build_absolute_uri(reverse("shop:checkout_cancel")),
                line_items=[
                    {
                        "price_data": {
                            "currency": "usd",
                            "product_data": {"name": item.product.title},
                            "unit_amount": int(item.product.price * 100),
                        },
                        "quantity": item.quantity,
                    }
                    for item in items
                ],
                metadata={"order_id": str(order.id)},
            )
        except Exception:
            order.delete()
            messages.error(request, "Stripe checkout could not be started. Try again.")
            return redirect("shop:checkout")
        order.stripe_session_id = session.id
        order.save(update_fields=["stripe_session_id"])
        return redirect(session.url, permanent=False)
    return render(request, "shop/checkout.html", {"cart": cart, "items": items, "stripe_missing": False})


def _fulfill_order(order):
    if order.status == Order.Status.PAID:
        return
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        if locked.status == Order.Status.PAID:
            return
        items = list(locked.items.all())
        products = {}
        for item in items:
            product = Product.objects.select_for_update().get(pk=item.product_id)
            products[item.pk] = product
            if product.stock < item.quantity or product.status != Product.Status.PUBLISHED:
                locked.status = Order.Status.CANCELLED
                locked.save(update_fields=["status"])
                return
        for item in items:
            product = products[item.pk]
            product.stock -= item.quantity
            product.save(update_fields=["stock"])
        locked.status = Order.Status.PAID
        locked.save(update_fields=["status"])
        CartItem.objects.filter(cart__buyer=locked.buyer).delete()


@role_required(User.Role.BUYER)
def checkout_success(request):
    session_id = request.GET.get("session_id", "")
    order = get_object_or_404(Order, buyer=request.user, stripe_session_id=session_id)
    if settings.STRIPE_SECRET_KEY:
        stripe.api_key = settings.STRIPE_SECRET_KEY
        session = stripe.checkout.Session.retrieve(session_id)
        if session.payment_status == "paid":
            _fulfill_order(order)
            order.refresh_from_db()
    return render(request, "shop/checkout_success.html", {"order": order})


@role_required(User.Role.BUYER)
def checkout_cancel(request):
    messages.info(request, "Checkout was cancelled. Your cart is unchanged.")
    return redirect("shop:cart")


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse(status=400)
    payload = request.body
    sig = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.STRIPE_WEBHOOK_SECRET)
    except Exception:
        return HttpResponse(status=400)
    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        order = Order.objects.filter(stripe_session_id=session.get("id")).first()
        if order and session.get("payment_status") == "paid":
            _fulfill_order(order)
    return HttpResponse(status=200)


@role_required(User.Role.BUYER)
def order_list(request):
    orders = request.user.orders.prefetch_related("items")
    return render(request, "shop/orders.html", {"orders": orders})


@role_required(User.Role.SELLER)
def seller_dashboard(request):
    products = request.user.products.select_related("category")
    return render(
        request,
        "shop/seller_dashboard.html",
        {
            "products": products,
            "published_count": products.filter(status=Product.Status.PUBLISHED).count(),
            "pending_count": products.filter(status=Product.Status.PENDING).count(),
            "rejected_count": products.filter(status=Product.Status.REJECTED).count(),
            "unpublished_count": products.filter(status=Product.Status.UNPUBLISHED).count(),
        },
    )


@role_required(User.Role.SELLER)
def seller_product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save(commit=False)
        product.seller = request.user
        product.status = Product.Status.PENDING
        product.live_price = None
        product.save()
        messages.success(request, "Product submitted for owner review.")
        return redirect("shop:seller_dashboard")
    return render(request, "shop/product_form.html", {"form": form, "title": "List a product"})


@role_required(User.Role.SELLER)
def seller_product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk, seller=request.user)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save(commit=False)
        product.status = Product.Status.PENDING
        product.live_price = None
        product.save()
        messages.success(request, "Changes submitted for owner review.")
        return redirect("shop:seller_dashboard")
    return render(request, "shop/product_form.html", {"form": form, "title": "Edit product"})


@role_required(User.Role.OWNER)
def owner_dashboard(request):
    paid_orders = Order.objects.filter(status=Order.Status.PAID)
    sold_total = paid_orders.aggregate(total=Sum("total"))["total"] or Decimal("0.00")
    return render(
        request,
        "shop/owner_dashboard.html",
        {
            "sold_total": sold_total,
            "order_count": paid_orders.count(),
            "pending_count": Product.objects.filter(status=Product.Status.PENDING).count(),
            "live_count": Product.objects.filter(status=Product.Status.PUBLISHED).count(),
            "recent_orders": paid_orders.select_related("buyer")[:8],
            "sold_items": OrderItem.objects.filter(order__status=Order.Status.PAID).select_related("order", "seller")[:20],
            "pending_products": Product.objects.filter(status=Product.Status.PENDING).select_related("seller", "category"),
            "live_products": Product.objects.filter(status=Product.Status.PUBLISHED).select_related("seller"),
        },
    )


@role_required(User.Role.OWNER)
def owner_pending(request):
    products = Product.objects.filter(status=Product.Status.PENDING).select_related("seller", "category")
    return render(request, "shop/owner_pending.html", {"products": products})


@role_required(User.Role.OWNER)
@require_POST
def owner_approve(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.Status.PENDING)
    form = ReviewProductForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid live price.")
        return redirect("shop:owner_pending")
    product.live_price = form.cleaned_data["live_price"]
    product.status = Product.Status.PUBLISHED
    product.save(update_fields=["live_price", "status", "updated_at"])
    messages.success(request, f"{product.title} is now live at ${product.live_price}.")
    return redirect("shop:owner_pending")


@role_required(User.Role.OWNER)
@require_POST
def owner_reject(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.Status.PENDING)
    product.status = Product.Status.REJECTED
    product.save(update_fields=["status", "updated_at"])
    messages.success(request, f"{product.title} was rejected.")
    return redirect("shop:owner_pending")


@role_required(User.Role.OWNER)
@require_POST
def owner_unpublish(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.Status.PUBLISHED)
    product.status = Product.Status.UNPUBLISHED
    product.save(update_fields=["status", "updated_at"])
    messages.success(request, f"{product.title} was unpublished.")
    return redirect("shop:owner_dashboard")


@role_required(User.Role.OWNER)
@require_POST
def owner_update_price(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.Status.PUBLISHED)
    form = ReviewProductForm(request.POST)
    if form.is_valid():
        product.live_price = form.cleaned_data["live_price"]
        product.save(update_fields=["live_price", "updated_at"])
        messages.success(request, f"Updated live price for {product.title}.")
    else:
        messages.error(request, "Enter a valid live price.")
    return redirect("shop:owner_dashboard")
