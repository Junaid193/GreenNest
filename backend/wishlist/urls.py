from django.urls import path
from .views import WishlistAPIView, RemoveWishlistItemAPIView

urlpatterns = [
    path('', WishlistAPIView.as_view(), name='wishlist'),
    path(
        '<int:product_id>/remove/',
        RemoveWishlistItemAPIView.as_view(),
        name='wishlist-remove'
    ),
]