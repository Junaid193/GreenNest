from django.urls import path

from .views import ProductReviewListCreateAPIView, SellerReviewListCreateAPIView

urlpatterns = [
    path('products/<int:product_id>/', ProductReviewListCreateAPIView.as_view(), name='product-reviews'),
    path('stores/<slug:business_slug>/', SellerReviewListCreateAPIView.as_view(), name='seller-reviews'),
]
