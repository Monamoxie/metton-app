from rest_framework.permissions import BasePermission

from event.services.calendar_access_service import CalendarAccessService


class CanViewCalendar(BasePermission):
    def has_object_permission(self, request, view, obj) -> bool:
        return CalendarAccessService.can_view(obj, request.user)


class CanManageCalendar(BasePermission):
    def has_object_permission(self, request, view, obj) -> bool:
        return CalendarAccessService.can_manage(obj, request.user)
