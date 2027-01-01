from django.urls import path

from customer.views import ContactDetailView, ContactListView

urlpatterns = [
    path("", ContactListView.as_view(), name="guest-list"),
    path("<uuid:contact_id>/", ContactDetailView.as_view(), name="guest-detail"),
]
