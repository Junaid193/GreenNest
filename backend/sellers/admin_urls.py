from django.urls import path

from .admin_views import (
    AdminSellerDetailAPIView,
    AdminSellerNoticeListCreateAPIView,
    AdminAnalyticsAPIView,
    AdminCategoryDetailAPIView,
    AdminCategoryListCreateAPIView,
    AdminOrderListAPIView,
    AdminOrderStatusUpdateAPIView,
    AdminOverviewAPIView,
    AdminProductDetailAPIView,
    AdminProductImageDetailAPIView,
    AdminProductImagePrimaryAPIView,
    AdminProductImageReorderAPIView,
    AdminProductImageUploadAPIView,
    AdminProductListAPIView,
    AdminProductStatusUpdateAPIView,
    AdminSellerListAPIView,
    AdminSellerStatusUpdateAPIView,
    AdminUserListAPIView,
    AdminUserStatusUpdateAPIView,
)

urlpatterns = [
    path('overview/', AdminOverviewAPIView.as_view(), name='admin-overview'),
    path('sellers/', AdminSellerListAPIView.as_view(), name='admin-seller-list'),
    path(
        'sellers/<int:pk>/',
        AdminSellerDetailAPIView.as_view(),
        name='admin-seller-detail',
    ),
    path(
        'sellers/<int:pk>/status/',
        AdminSellerStatusUpdateAPIView.as_view(),
        name='admin-seller-status',
    ),
    path(
        'sellers/<int:pk>/notices/',
        AdminSellerNoticeListCreateAPIView.as_view(),
        name='admin-seller-notices',
    ),
    path('products/', AdminProductListAPIView.as_view(), name='admin-product-list'),
    path(
        'products/<int:pk>/',
        AdminProductDetailAPIView.as_view(),
        name='admin-product-detail',
    ),
    path(
        'products/<int:pk>/status/',
        AdminProductStatusUpdateAPIView.as_view(),
        name='admin-product-status',
    ),
    path(
        'products/<int:pk>/images/',
        AdminProductImageUploadAPIView.as_view(),
        name='admin-product-image-upload',
    ),
    path(
        'products/<int:pk>/images/reorder/',
        AdminProductImageReorderAPIView.as_view(),
        name='admin-product-image-reorder',
    ),
    path(
        'products/<int:pk>/images/<int:image_id>/primary/',
        AdminProductImagePrimaryAPIView.as_view(),
        name='admin-product-image-primary',
    ),
    path(
        'products/<int:pk>/images/<int:image_id>/',
        AdminProductImageDetailAPIView.as_view(),
        name='admin-product-image-detail',
    ),
    path('categories/', AdminCategoryListCreateAPIView.as_view(), name='admin-category-list'),
    path(
        'categories/<int:pk>/',
        AdminCategoryDetailAPIView.as_view(),
        name='admin-category-detail',
    ),
    path('users/', AdminUserListAPIView.as_view(), name='admin-user-list'),
    path('users/<int:pk>/status/', AdminUserStatusUpdateAPIView.as_view(), name='admin-user-status'),
    path('orders/', AdminOrderListAPIView.as_view(), name='admin-order-list'),
    path('orders/<int:pk>/status/', AdminOrderStatusUpdateAPIView.as_view(), name='admin-order-status'),
    path('analytics/', AdminAnalyticsAPIView.as_view(), name='admin-analytics'),
]
