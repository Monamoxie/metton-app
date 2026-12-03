from typing import Any, Union
from django.http import HttpRequest, HttpResponse
from django.views.generic import CreateView
import json
from event.enums import EventTypes
from event.models import Event
from event.services import BookingService
from identity.models.user import User
from event.forms.booking_form import BookingForm
from django.http import JsonResponse


class BookingView(CreateView):
    public_id: Any
    data: dict
    user: Union[User, None]

    model = Event

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        self.public_id = kwargs.get("public_id")
        self.data = json.loads(request.body.decode("utf-8"))
        self.user = User.objects.filter(public_id=self.public_id).first()

        form = BookingForm(data=self.data, user=self.user)

        if form.is_valid():
            return self.form_valid(form)
        else:
            return self.form_invalid(form)

    def form_valid(self, form):
        event = form.save(commit=False)

        event.user = self.user
        event.type = EventTypes.PUBLIC.value
        event.timezone = form.cleaned_data["user_timezone"]
        # "email" is a declared form field, not a model field, so ModelForm doesn't save it
        event.attendees = form.cleaned_data["email"]
        event.status = BookingService.status_for_host(self.user)
        event.save()
        BookingService.notify_new_booking(event)

        return JsonResponse({"message": "Booking completed", "errors": []}, status=200)

    def form_invalid(self, form):
        return JsonResponse(
            {"message": "Please fix the following errors", "errors": form.errors},
            status=400,
        )
