from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from accounts import views

urlpatterns = [
    path('', views.home, name='home'),
    path('admin/', admin.site.urls),

    path('api/', views.home, name='api-home'),
    path('api/products/', include('products.urls')),
    path('api/categories/', include('categories.urls')),
    path('api/auth/', include('accounts.urls')),
    path('api/cart/', include('cart.urls')),

    # JWT Authentication
    path(
        'api/auth/login/',
        TokenObtainPairView.as_view(),
        name='token_obtain_pair'
    ),

    path(
        'api/auth/refresh/',
        TokenRefreshView.as_view(),
        name='token_refresh'
    ),
]