
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.authentication import (
    SessionAuthentication,
    BasicAuthentication
)
from rest_framework.permissions import IsAuthenticated

from .models import ExaminationType, Examination
from .serializers import (
    ExaminationTypeSerializer,
    ExaminationSerializer
)


class ExaminationTypeViewSet(viewsets.ModelViewSet):
    queryset = ExaminationType.objects.all()
    serializer_class = ExaminationTypeSerializer

    authentication_classes = [
        SessionAuthentication,
        BasicAuthentication
    ]
    permission_classes = [IsAuthenticated]


class ExaminationViewSet(viewsets.ModelViewSet):
    serializer_class = ExaminationSerializer

    authentication_classes = [
        SessionAuthentication,
        BasicAuthentication
    ]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Examination.objects.select_related(
            "patient",
            "disease_case",
            "examination_type"
        )

        patient_id = self.request.query_params.get("patient")

        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)

        archived = self.request.query_params.get(
            "archived",
            "false"
        )

        # При восстановлении разрешаем получить архивную запись.
        if self.action == "restore":
            pass
        elif archived == "true":
            queryset = queryset.filter(is_archived=True)
        elif archived == "all":
            pass
        else:
            queryset = queryset.filter(is_archived=False)

        return queryset

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        examination = self.get_object()

        if examination.is_archived:
            return Response(
                {"detail": "Обследование уже находится в архиве."},
                status=status.HTTP_400_BAD_REQUEST
            )

        examination.is_archived = True
        examination.save(update_fields=["is_archived"])

        return Response({
            "detail": "Обследование перемещено в архив."
        })

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        examination = self.get_object()

        if not examination.is_archived:
            return Response(
                {"detail": "Обследование уже активно."},
                status=status.HTTP_400_BAD_REQUEST
            )

        examination.is_archived = False
        examination.save(update_fields=["is_archived"])

        return Response({
            "detail": "Обследование восстановлено."
        })

    def destroy(self, request, *args, **kwargs):
        return Response(
            {
                "detail": (
                    "Физическое удаление обследований запрещено. "
                    "Используйте архивирование."
                )
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )
