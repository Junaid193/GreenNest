
from rest_framework import serializers
from .models import User


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8
    )

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'password',
            'phone_number',
        )
        read_only_fields = ('id',)

    def create(self, validated_data):
        user = User.objects.create_user(
            **validated_data
        )
        return user


class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'phone_number',
            'role',
        )
        read_only_fields = ('id', 'username', 'role')
