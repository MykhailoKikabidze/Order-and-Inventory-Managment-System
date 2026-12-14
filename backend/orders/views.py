from rest_framework.authentication import SessionAuthentication
from rest_framework.generics import CreateAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import DjangoModelPermissions, IsAdminUser

from .models import Order
from .serializers import OrderSerializer


class OrderModelPermissions(DjangoModelPermissions):
    perms_map = {
        **DjangoModelPermissions.perms_map,
        "GET": ["%(app_label)s.view_%(model_name)s"],
        "HEAD": ["%(app_label)s.view_%(model_name)s"],
    }


class OrderCreateView(CreateAPIView):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    authentication_classes = (SessionAuthentication,)
    permission_classes = (IsAdminUser, OrderModelPermissions)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class OrderDetailView(RetrieveUpdateAPIView):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    http_method_names = ("get", "patch", "head", "options")
    authentication_classes = (SessionAuthentication,)
    permission_classes = (IsAdminUser, OrderModelPermissions)
