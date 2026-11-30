from django.db import models


class Warehouse(models.Model):
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=125)
    street = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = ()