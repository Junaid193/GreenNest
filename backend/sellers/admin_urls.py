from django.urls import path

from .admin_views import (
    AdminAnalyticsAPIView,
    AdminCategoryDetailAPIView,
    AdminCategoryListCreateAPIView,
    AdminOrderListAPIView,
    AdminOrderStatusUpdateAPIView,
    AdminOverviewAPIView,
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
        'sellers/<int:pk>/status/',
        AdminSellerStatusUpdateAPIView.as_view(),
        name='admin-seller-status',
    ),
    path('products/', AdminProductListAPIView.as_view(), name='admin-product-list'),
    path(
        'products/<int:pk>/status/',
        AdminProductStatusUpdateAPIView.as_view(),
        name='admin-product-status',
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
