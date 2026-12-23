from django import forms

from .models import Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'category', 'cost', 'price', 'quantity', 'picture']
        widgets = {'picture': forms.RadioSelect}
