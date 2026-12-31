from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Product, User


class EmailLoginForm(AuthenticationForm):
    username = forms.EmailField(label="Email")


class RoleForm(forms.Form):
    role = forms.ChoiceField(
        choices=[
            (User.Role.BUYER, "Buyer"),
            (User.Role.SELLER, "Seller"),
            (User.Role.OWNER, "Owner"),
        ],
        widget=forms.RadioSelect,
    )


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["title", "category", "description", "image", "proposed_price", "stock"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }

    def clean_proposed_price(self):
        price = self.cleaned_data["proposed_price"]
        if price <= 0:
            raise forms.ValidationError("Enter a price greater than zero.")
        return price


class ReviewProductForm(forms.Form):
    live_price = forms.DecimalField(max_digits=10, decimal_places=2, min_value=0.01)
