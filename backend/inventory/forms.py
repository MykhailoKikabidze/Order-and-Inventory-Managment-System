from catalogue.models import Product
from django import forms

from inventory.models import MovementType, Warehouse


class StockMovementForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.all())
    warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.filter(is_active=True)
    )
    movement_type = forms.ChoiceField(choices=MovementType.choices)
    quantity_change = forms.DecimalField(max_digits=12, decimal_places=3)
    reason = forms.CharField()
