from django.contrib import admin

from .models import Cart, CartItem, Category, Order, OrderItem, Product, User

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "full_name", "role", "google_id", "is_staff")
    search_fields = ("email", "full_name", "google_id")
admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)
