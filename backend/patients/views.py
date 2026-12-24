
from rest_framework import viewsets
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter

from .models import Patient
from .serializers import PatientSerializer


class PatientViewSet(viewsets.ModelViewSet):
    serializer_class = PatientSerializer

    authentication_classes = [
        SessionAuthentication,
        BasicAuthentication,
    ]

    permission_classes = [IsAuthenticated]

    filter_backends = [SearchFilter]

    search_fields = [
        "last_name",
        "first_name",
        "patronymic",
        "addresses__locality",
        "addresses__street",
        "addresses__house",
    ]

    def get_queryset(self):
        queryset = Patient.objects.prefetch_related("addresses")

        # Фильтруем только список пациентов.
        # Для редактирования и восстановления доступны все пациенты.
        if self.action == "list":
            archived = self.request.query_params.get("archived", "false")

            if archived == "true":
                queryset = queryset.filter(is_archived=True)
            elif archived != "all":
                queryset = queryset.filter(is_archived=False)

        return queryset.distinct()

    def perform_destroy(self, instance):
        # Вместо удаления перемещаем пациента в архив.
        instance.is_archived = True
        instance.save(update_fields=["is_archived", "updated_at"])
