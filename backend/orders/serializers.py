from django.db import transaction
from rest_framework import serializers

from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = (
            "product",
            "quantity",
            "unit_price",
        )

    def validate_product(self, product):
        order = self.root.instance
        already_on_order = (
            order is not None and order.orderitem_set.filter(product=product).exists()
        )
        if not product.is_active and not already_on_order:
            raise serializers.ValidationError("Choose an active product.")

        return product

    def validate(self, attrs):
        if "product" not in attrs:
            raise serializers.ValidationError({"product": "This field is required."})
        if "quantity" not in attrs:
            raise serializers.ValidationError({"quantity": "This field is required."})
        if "unit_price" not in attrs:
            raise serializers.ValidationError({"unit_price": "This field is required."})
        if (
            attrs["product"].base_unit == "each"
            and attrs["quantity"] != attrs["quantity"].to_integral_value()
        ):
            raise serializers.ValidationError(
                {"quantity": "Items must have a whole quantity."}
            )
        if attrs["quantity"] <= 0:
            raise serializers.ValidationError(
                {"quantity": "Items must have a positive quantity"}
            )

        if attrs["unit_price"] < 0:
            raise serializers.ValidationError(
                {"unit_price": "Items must have a non-negative unit_price"}
            )

        return attrs


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, required=False, source="orderitem_set")

    class Meta:
        model = Order

        fields = (
            "id",
            "customer_name",
            "customer_email",
            "customer_phone",
            "customer_tax_identifier",
            "delivery_building_number",
            "delivery_street",
            "delivery_city",
            "delivery_country",
            "delivery_postal_code",
            "status",
            "currency",
            "warehouse",
            "created_at",
            "updated_at",
            "items",
        )

        read_only_fields = (
            "id",
            "status",
            "created_at",
            "updated_at",
        )

    def create(self, validated_data):
        items_data = validated_data.pop("orderitem_set", [])

        with transaction.atomic():
            order = Order.objects.create(**validated_data)

            for item_data in items_data:
                OrderItem.objects.create(order=order, **item_data)

        return order

    def validate_items(self, items):
        product_ids = [item["product"].pk for item in items]

        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError(
                "Each product may appear only once per order."
            )

        return items

    def update(self, instance, validated_data):
        with transaction.atomic():
            items_data = validated_data.pop("orderitem_set", None)
            instance = super().update(instance, validated_data)

            if items_data is not None:
                existing = {
                    line.product_id: line for line in instance.orderitem_set.all()
                }

                for item_data in items_data:
                    product_id = item_data["product"].pk
                    line = existing.pop(product_id, None)

                    if line is None:
                        OrderItem.objects.create(order=instance, **item_data)
                    else:
                        line.quantity = item_data["quantity"]
                        line.unit_price = item_data["unit_price"]
                        line.save(update_fields=["quantity", "unit_price"])

                for line in existing.values():
                    line.delete()

        return instance
