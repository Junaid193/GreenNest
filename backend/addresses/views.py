from django.db import transaction
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import Address
from .serializers import AddressSerializer


class AddressListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(
            user=self.request.user
        ).order_by('-is_default', '-created_at')

    def perform_create(self, serializer):
        with transaction.atomic():
            is_first_address = not Address.objects.filter(
                user=self.request.user
            ).exists()

            make_default = (
                serializer.validated_data.get('is_default', False)
                or is_first_address
            )

            if make_default:
                Address.objects.filter(
                    user=self.request.user
                ).update(is_default=False)

            serializer.save(
                user=self.request.user,
                is_default=make_default
            )


class AddressDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_update(self, serializer):
        with transaction.atomic():
            make_default = serializer.validated_data.get(
                'is_default',
                serializer.instance.is_default
            )

            if make_default:
                Address.objects.filter(
                    user=self.request.user
                ).exclude(
                    pk=serializer.instance.pk
                ).update(is_default=False)

            serializer.save()