from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email as django_validate_email
from django.utils.text import slugify
from rest_framework import serializers

from accounts.models import User
from accounts.validators import validate_mobile_number
from categories.models import Category
from products.models import Product, ProductImage
from products.serializers import ProductImageSerializer
from .models import SellerProfile


class SellerRegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    seller_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=8)
    business_name = serializers.CharField(max_length=200)
    business_description = serializers.CharField(required=False, allow_blank=True, default='')
    business_address = serializers.CharField()
    city = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    state = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    pincode = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    business_email = serializers.EmailField(required=False, allow_blank=True, default='')
    business_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')

    def validate_username(self, value):
        cleaned = value.strip()
        if User.objects.filter(username__iexact=cleaned).exists():
            raise serializers.ValidationError('A user with that username already exists.')
        return cleaned

    def validate_email(self, value):
        normalized = value.strip().lower()
        django_validate_email(normalized)
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError('An account with this email address already exists.')
        return normalized

    def validate_phone_number(self, value):
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc

    def validate_business_phone(self, value):
        if not (value or '').strip():
            return ''
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            phone_number=validated_data['phone_number'],
            role=User.Role.SELLER,
            is_staff=False,
            is_superuser=False,
            is_active=False,
            is_email_verified=False,
        )

        profile = SellerProfile.objects.create(
            user=user,
            seller_name=validated_data['seller_name'].strip(),
            phone_number=validated_data['phone_number'].strip(),
            business_name=validated_data['business_name'].strip(),
            business_description=validated_data.get('business_description', '').strip(),
            business_address=validated_data['business_address'].strip(),
            city=validated_data.get('city', '').strip(),
            state=validated_data.get('state', '').strip(),
            pincode=validated_data.get('pincode', '').strip(),
            business_email=(validated_data.get('business_email') or validated_data['email']).strip(),
            business_phone=(validated_data.get('business_phone') or validated_data['phone_number']).strip(),
            approval_status=SellerProfile.ApprovalStatus.PENDING,
        )
        return user, profile


class SellerProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    is_email_verified = serializers.BooleanField(source='user.is_email_verified', read_only=True)
    phone_number = serializers.CharField(max_length=20)
    business_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_phone_number(self, value):
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc

    def validate_business_phone(self, value):
        if not (value or '').strip():
            return ''
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc

    class Meta:
        model = SellerProfile
        fields = (
            'id',
            'username',
            'email',
            'is_email_verified',
            'seller_name',
            'phone_number',
            'business_name',
            'business_slug',
            'business_description',
            'business_address',
            'city',
            'state',
            'pincode',
            'business_email',
            'business_phone',
            'logo_url',
            'approval_status',
            'rejection_reason',
            'reviewed_at',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'username',
            'email',
            'is_email_verified',
            'business_slug',
            'logo_url',
            'approval_status',
            'rejection_reason',
            'reviewed_at',
            'created_at',
            'updated_at',
        )


class PublicSellerStoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = SellerProfile
        fields = (
            'id',
            'business_name',
            'business_slug',
            'business_description',
            'city',
            'state',
            'logo_url',
            'created_at',
        )


class SellerProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    slug = serializers.SlugField(required=False, allow_blank=True)
    final_price = serializers.DecimalField(
        source='effective_price',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    discount_percentage = serializers.IntegerField(read_only=True)
    stock_status = serializers.CharField(read_only=True)
    submit_for_approval = serializers.BooleanField(write_only=True, required=False, default=True)

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'slug',
            'scientific_name',
            'short_description',
            'description',
            'category',
            'category_name',
            'subcategory',
            'brand_name',
            'tags',
            'price',
            'discount_price',
            'cost_price',
            'tax_rate',
            'final_price',
            'discount_percentage',
            'sku',
            'stock_quantity',
            'low_stock_threshold',
            'stock_status',
            'plant_type',
            'sunlight',
            'watering_frequency',
            'watering_instructions',
            'soil_type',
            'humidity_requirements',
            'temperature_range',
            'height',
            'plant_width',
            'pot_size',
            'pot_material',
            'flowering_season',
            'growth_rate',
            'plant_age',
            'suitability',
            'pet_safe',
            'difficulty_level',
            'fertilizer_requirements',
            'maintenance_instructions',
            'propagation_instructions',
            'weight_grams',
            'package_dimensions',
            'shipping_available',
            'delivery_restrictions',
            'estimated_dispatch_days',
            'return_eligible',
            'image_url',
            'images',
            'is_active',
            'is_featured',
            'approval_status',
            'rejection_reason',
            'submit_for_approval',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'final_price',
            'discount_percentage',
            'stock_status',
            'is_featured',
            'approval_status',
            'rejection_reason',
            'created_at',
            'updated_at',
        )

    def validate(self, attrs):
        price = attrs.get('price', self.instance.price if self.instance else None)
        discount_price = attrs.get(
            'discount_price',
            self.instance.discount_price if self.instance else None,
        )

        if price is not None and price <= 0:
            raise serializers.ValidationError({'price': 'Price must be greater than zero.'})

        if discount_price is not None:
            if discount_price <= 0:
                raise serializers.ValidationError({
                    'discount_price': 'Discount price must be greater than zero.'
                })
            if price is not None and discount_price >= price:
                raise serializers.ValidationError({
                    'discount_price': 'Discount price must be lower than the regular price.'
                })

        return attrs

    def _generate_unique_slug(self, name: str, requested_slug: str = '') -> str:
        base = slugify(requested_slug or name) or 'plant'
        candidate = base
        counter = 1
        qs = Product.objects.all()
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        while qs.filter(slug=candidate).exists():
            candidate = f'{base}-{counter}'
            counter += 1
        return candidate

    def create(self, validated_data):
        validated_data.pop('submit_for_approval', True)
        requested_slug = validated_data.pop('slug', '')
        validated_data['slug'] = self._generate_unique_slug(
            validated_data['name'],
            requested_slug,
        )
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('submit_for_approval', None)
        requested_slug = validated_data.pop('slug', None)
        if requested_slug is not None and requested_slug.strip():
            validated_data['slug'] = self._generate_unique_slug(
                validated_data.get('name', instance.name),
                requested_slug,
            )
        return super().update(instance, validated_data)


class AdminSellerProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    is_email_verified = serializers.BooleanField(source='user.is_email_verified', read_only=True)
    product_count = serializers.SerializerMethodField()

    def get_product_count(self, obj):
        annotated = getattr(obj, 'annotated_product_count', None)
        if annotated is not None:
            return annotated
        return obj.user.products.count()

    class Meta:
        model = SellerProfile
        fields = (
            'id',
            'user',
            'username',
            'email',
            'is_email_verified',
            'seller_name',
            'phone_number',
            'business_name',
            'business_slug',
            'business_description',
            'business_address',
            'city',
            'state',
            'pincode',
            'business_email',
            'business_phone',
            'logo_url',
            'approval_status',
            'rejection_reason',
            'reviewed_at',
            'product_count',
            'created_at',
            'updated_at',
        )


class AdminSellerStatusSerializer(serializers.Serializer):
    approval_status = serializers.ChoiceField(choices=SellerProfile.ApprovalStatus.choices)
    rejection_reason = serializers.CharField(required=False, allow_blank=True, default='')


class AdminProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    seller_username = serializers.CharField(source='seller.username', read_only=True, default='')
    seller_store_name = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'slug',
            'scientific_name',
            'short_description',
            'description',
            'category',
            'category_name',
            'seller',
            'seller_username',
            'seller_store_name',
            'price',
            'discount_price',
            'sku',
            'stock_quantity',
            'low_stock_threshold',
            'image_url',
            'images',
            'is_active',
            'is_featured',
            'approval_status',
            'rejection_reason',
            'created_at',
            'updated_at',
        )

    def get_seller_store_name(self, obj):
        if obj.seller_id and hasattr(obj.seller, 'seller_profile'):
            return obj.seller.seller_profile.business_name
        return 'GreenNest Nursery'


class AdminProductStatusSerializer(serializers.Serializer):
    approval_status = serializers.ChoiceField(
        choices=Product.ApprovalStatus.choices,
        required=False,
    )
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    is_featured = serializers.BooleanField(required=False)


class AdminCategorySerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False, allow_blank=True)
    product_count = serializers.IntegerField(source='products.count', read_only=True)

    class Meta:
        model = Category
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'image',
            'is_active',
            'product_count',
            'created_at',
        )
        read_only_fields = ('id', 'product_count', 'created_at')

    def _generate_unique_slug(self, name: str, requested_slug: str = '') -> str:
        base = slugify(requested_slug or name) or 'category'
        candidate = base
        counter = 1
        qs = Category.objects.all()
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        while qs.filter(slug=candidate).exists():
            candidate = f'{base}-{counter}'
            counter += 1
        return candidate

    def create(self, validated_data):
        requested_slug = validated_data.pop('slug', '')
        validated_data['slug'] = self._generate_unique_slug(validated_data['name'], requested_slug)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        requested_slug = validated_data.pop('slug', None)
        if requested_slug is not None and requested_slug.strip():
            validated_data['slug'] = self._generate_unique_slug(
                validated_data.get('name', instance.name),
                requested_slug,
            )
        return super().update(instance, validated_data)


class AdminUserListSerializer(serializers.ModelSerializer):
    seller_status = serializers.SerializerMethodField()
    business_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'phone_number',
            'role',
            'is_active',
            'is_email_verified',
            'seller_status',
            'business_name',
            'date_joined',
        )

    def get_seller_status(self, obj):
        profile = getattr(obj, 'seller_profile', None)
        return profile.approval_status if profile else None

    def get_business_name(self, obj):
        profile = getattr(obj, 'seller_profile', None)
        return profile.business_name if profile else None
