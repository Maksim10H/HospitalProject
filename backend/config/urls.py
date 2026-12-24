
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/", include("patients.urls")),
    path("api/", include("diseases.urls")),
    path("api/", include("examinations.urls")),

    path("api-auth/", include("rest_framework.urls")),
]
