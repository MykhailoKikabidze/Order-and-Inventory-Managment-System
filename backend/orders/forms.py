from django import forms

from .models import OrderItem


class OrderItemForm(forms.ModelForm):
    class Meta:
        model = OrderItem
        fields = "__all__"

    def clean_product(self):
        product = self.cleaned_data["product"]
        is_new_selection = (
            self.instance.pk is None or self.instance.product_id != product.pk
        )

        if is_new_selection and not product.is_active:
            raise forms.ValidationError("Choose an active product.")

        return product
