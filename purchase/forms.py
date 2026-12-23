from django import forms


class PurchaseForm(forms.Form):
    supplier = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'list': 'suppliers', 'autocomplete': 'off'}),
    )
