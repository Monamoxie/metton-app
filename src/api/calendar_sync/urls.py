from django.urls import path

from calendar_sync.views import GoogleAuthorizeView, GoogleCallbackView, GoogleConnectionView

urlpatterns = [
    path("google/", GoogleConnectionView.as_view(), name="google-connection"),
    path("google/authorize/", GoogleAuthorizeView.as_view(), name="google-authorize"),
    path("google/callback/", GoogleCallbackView.as_view(), name="google-callback"),
]
