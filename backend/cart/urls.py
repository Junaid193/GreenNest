from django.urls import path

from .views import (
    CartDetailAPIView,
    AddToCartAPIView,
    UpdateCartItemAPIView,
    RemoveCartItemAPIView,
    ClearCartAPIView,
)

urlpatterns = [
    path('', CartDetailAPIView.as_view(), name='cart-detail'),
    path('add/', AddToCartAPIView.as_view(), name='cart-add'),
    path('clear/', ClearCartAPIView.as_view(), name='cart-clear'),
    path('items/<int:pk>/', UpdateCartItemAPIView.as_view(), name='cart-update'),
    path('items/<int:pk>/remove/', RemoveCartItemAPIView.as_view(), name='cart-remove'),
]