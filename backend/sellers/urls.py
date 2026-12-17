from django.urls import path

from .views import (
    PublicSellerStoreAPIView,
    SellerDashboardOverviewAPIView,
    SellerLogoUploadAPIView,
    SellerNoticeListAPIView,
    SellerNoticeMarkReadAPIView,
    SellerOrderListAPIView,
    SellerOrderStatusUpdateAPIView,
    SellerAnalyticsAPIView,
    SellerCustomerReviewsAPIView,
    SellerProductDetailAPIView,
    SellerProductDuplicateAPIView,
    SellerProductImageDetailAPIView,
    SellerProductImagePrimaryAPIView,
    SellerProductImageReorderAPIView,
    SellerProductImageUploadAPIView,
    SellerProductListCreateAPIView,
    SellerProductSubmitAPIView,
    SellerProfileAPIView,
    SellerRegisterAPIView,
)

urlpatterns = [
    path('register/', SellerRegisterAPIView.as_view(), name='seller-register'),
    path('profile/', SellerProfileAPIView.as_view(), name='seller-profile'),
    path('profile/logo/', SellerLogoUploadAPIView.as_view(), name='seller-logo-upload'),
    path('stores/<slug:business_slug>/', PublicSellerStoreAPIView.as_view(), name='public-seller-store'),
    path('dashboard/', SellerDashboardOverviewAPIView.as_view(), name='seller-dashboard'),
    path('notices/', SellerNoticeListAPIView.as_view(), name='seller-notice-list'),
    path(
        'notices/<int:pk>/read/',
        SellerNoticeMarkReadAPIView.as_view(),
        name='seller-notice-mark-read',
    ),
    path('orders/', SellerOrderListAPIView.as_view(), name='seller-order-list'),
    path('orders/<int:pk>/status/', SellerOrderStatusUpdateAPIView.as_view(), name='seller-order-status'),
    path('analytics/', SellerAnalyticsAPIView.as_view(), name='seller-analytics'),
    path('reviews/', SellerCustomerReviewsAPIView.as_view(), name='seller-reviews-list'),
    path('products/', SellerProductListCreateAPIView.as_view(), name='seller-product-list'),
    path('products/<int:pk>/', SellerProductDetailAPIView.as_view(), name='seller-product-detail'),
    path(
        'products/<int:pk>/submit/',
        SellerProductSubmitAPIView.as_view(),
        name='seller-product-submit',
    ),
    path(
        'products/<int:pk>/duplicate/',
        SellerProductDuplicateAPIView.as_view(),
        name='seller-product-duplicate',
    ),
    path(
        'products/<int:pk>/images/',
        SellerProductImageUploadAPIView.as_view(),
        name='seller-product-image-upload',
    ),
    path(
        'products/<int:pk>/images/reorder/',
        SellerProductImageReorderAPIView.as_view(),
        name='seller-product-image-reorder',
    ),
    path(
        'products/<int:pk>/images/<int:image_id>/primary/',
        SellerProductImagePrimaryAPIView.as_view(),
        name='seller-product-image-primary',
    ),
    path(
        'products/<int:pk>/images/<int:image_id>/',
        SellerProductImageDetailAPIView.as_view(),
        name='seller-product-image-delete',
    ),
]
