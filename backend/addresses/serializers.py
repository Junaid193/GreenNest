from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.validators import validate_mobile_number
from .models import Address


class AddressSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=20,
        error_messages={
            'required': 'Delivery mobile number is required.',
            'blank': 'Delivery mobile number is required.',
        },
    )

    class Meta:
        model = Address
        fields = (
            'id',
            'full_name',
            'phone_number',
            'house_number',
            'road_name',
            'landmark',
            'city',
            'state',
            'pincode',
            'country',
            'latitude',
            'longitude',
            'address_type',
            'is_default',
            'created_at',
            'updated_at',
        )

        read_only_fields = ('id', 'created_at', 'updated_at')

    def validate_phone_number(self, value):
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc

    def validate(self, attrs):
        latitude = attrs.get(
            'latitude',
            self.instance.latitude if self.instance else None
        )
        longitude = attrs.get(
            'longitude',
            self.instance.longitude if self.instance else None
        )

        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({
                'latitude': 'Latitude must be between -90 and 90.'
            })

        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({
                'longitude': 'Longitude must be between -180 and 180.'
            })

        return attrs