
from rest_framework.routers import DefaultRouter
from .views import DiagnosisViewSet, DiseaseCaseViewSet

router = DefaultRouter()
router.register("diagnoses", DiagnosisViewSet, basename="diagnosis")
router.register("disease-cases", DiseaseCaseViewSet, basename="disease-case")

urlpatterns = router.urls
