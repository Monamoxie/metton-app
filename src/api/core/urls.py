"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path
from django.urls import include
from core import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

# Deprecated in favor of DRF ::: Migration to DRF in progress
urlpatterns = [
    path("admin/", admin.site.urls),
    path("identity/", include("identity.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("", include("home.urls")),
    # api specific :::
    path("api/v1/event/", include("event.urls")),
]

urlpatterns += [
    path("api/v1/identity/", include("identity.api_urls")),
    path("api/v1/platform/", include("home.api_urls")),
    path("api/v1/workspace/", include("workspace.urls")),
    path("api/v1/calendar-sync/", include("calendar_sync.urls")),
    path("api/v1/widget/", include("widget.urls")),
    path("api/v1/guests/", include("customer.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

# Serve static and media files during development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
