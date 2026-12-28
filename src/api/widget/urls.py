from django.urls import path

from widget.views import (
    WidgetBookView,
    WidgetConfigView,
    WidgetKeyDetailView,
    WidgetKeyListView,
    WidgetKeyRegenerateView,
    WidgetSlotsView,
)

urlpatterns = [
    path("keys/", WidgetKeyListView.as_view(), name="widget-key-list"),
    path("keys/<uuid:key_id>/", WidgetKeyDetailView.as_view(), name="widget-key-detail"),
    path("keys/<uuid:key_id>/regenerate/", WidgetKeyRegenerateView.as_view(), name="widget-key-regenerate"),
    path("<str:key>/config/", WidgetConfigView.as_view(), name="widget-config"),
    path("<str:key>/slots/", WidgetSlotsView.as_view(), name="widget-slots"),
    path("<str:key>/book/", WidgetBookView.as_view(), name="widget-book"),
]
