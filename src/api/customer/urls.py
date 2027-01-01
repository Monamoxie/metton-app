from django.urls import path

from customer.views import (
    ContactAttachmentView,
    ContactDetailView,
    ContactListView,
    ContactNoteView,
    ContactTimelineView,
)

urlpatterns = [
    path("", ContactListView.as_view(), name="guest-list"),
    path("<uuid:contact_id>/", ContactDetailView.as_view(), name="guest-detail"),
    path("<uuid:contact_id>/timeline/", ContactTimelineView.as_view(), name="guest-timeline"),
    path("<uuid:contact_id>/notes/", ContactNoteView.as_view(), name="guest-notes"),
    path("<uuid:contact_id>/notes/<uuid:note_id>/", ContactNoteView.as_view(), name="guest-note"),
    path("<uuid:contact_id>/files/", ContactAttachmentView.as_view(), name="guest-files"),
    path("<uuid:contact_id>/files/<uuid:file_id>/", ContactAttachmentView.as_view(), name="guest-file"),
]
