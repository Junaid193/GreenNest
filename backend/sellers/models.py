from django.conf import settings
from django.db import models
from django.utils.text import slugify


class SellerProfile(models.Model):

    class ApprovalStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='seller_profile',
    )
    seller_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=15)
    business_name = models.CharField(max_length=200)
    business_slug = models.SlugField(max_length=220, unique=True)
    business_description = models.TextField(blank=True)
    business_address = models.TextField()
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    business_email = models.EmailField(blank=True)
    business_phone = models.CharField(max_length=15, blank=True)
    logo_url = models.URLField(blank=True)
    logo_public_id = models.CharField(max_length=255, blank=True)

    approval_status = models.CharField(
        max_length=15,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_sellers',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.business_slug:
            base = slugify(self.business_name) or 'seller-store'
            candidate = base
            counter = 1
            while SellerProfile.objects.filter(business_slug=candidate).exclude(pk=self.pk).exists():
                candidate = f'{base}-{counter}'
                counter += 1
            self.business_slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.business_name} ({self.approval_status})'


class SellerNotice(models.Model):
    """Administrative notice sent by an admin/superadmin to a seller."""

    class NoticeType(models.TextChoices):
        INFO = 'INFO', 'Information'
        WARNING = 'WARNING', 'Warning'
        ACTION_REQUIRED = 'ACTION_REQUIRED', 'Action required'

    seller = models.ForeignKey(
        SellerProfile,
        on_delete=models.CASCADE,
        related_name='notices',
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notice_type = models.CharField(
        max_length=20,
        choices=NoticeType.choices,
        default=NoticeType.INFO,
    )
    is_read = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='sent_seller_notices',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Notice to {self.seller.business_name}: {self.title}'
