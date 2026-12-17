from django.contrib import admin
from django.urls import path, include

from accounts import views
from accounts.views import GreenNestTokenObtainPairView, GreenNestTokenRefreshView

urlpatterns = [
    path('', views.home, name='home'),
    path('api/health/', views.health_check, name='health-check'),
    path('admin/', admin.site.urls),

    path('api/', views.home, name='api-home'),
    path('api/products/', include('products.urls')),
    path('api/categories/', include('categories.urls')),
    path('api/auth/', include('accounts.urls')),
    path('api/cart/', include('cart.urls')),
    path('api/wishlist/', include('wishlist.urls')),
    path('api/addresses/', include('addresses.urls')),
    path('api/sellers/', include('sellers.urls')),
    path('api/admin/', include('sellers.admin_urls')),
    path('api/orders/', include('orders.urls')),
    path('api/payments/', include('orders.payment_urls')),
    path('api/reviews/', include('reviews.urls')),

    # JWT Authentication
    path(
        'api/auth/login/',
        GreenNestTokenObtainPairView.as_view(),
        name='token_obtain_pair'
    ),

    path(
        'api/auth/refresh/',
        GreenNestTokenRefreshView.as_view(),
        name='token_refresh'
    ),
]