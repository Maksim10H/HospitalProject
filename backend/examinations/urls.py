
from rest_framework.routers import DefaultRouter
from .views import ExaminationTypeViewSet, ExaminationViewSet

router = DefaultRouter()
router.register("examination-types", ExaminationTypeViewSet, basename="examination-type")
router.register("examinations", ExaminationViewSet, basename="examination")

urlpatterns = router.urls
