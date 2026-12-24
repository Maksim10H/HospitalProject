
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.authentication import (
    SessionAuthentication,
    BasicAuthentication
)
from rest_framework.permissions import IsAuthenticated

from .models import Diagnosis, DiseaseCase
from .serializers import DiagnosisSerializer, DiseaseCaseSerializer


class DiagnosisViewSet(viewsets.ModelViewSet):
    queryset = Diagnosis.objects.all()
    serializer_class = DiagnosisSerializer

    authentication_classes = [
        SessionAuthentication,
        BasicAuthentication
    ]
    permission_classes = [IsAuthenticated]


class DiseaseCaseViewSet(viewsets.ModelViewSet):
    serializer_class = DiseaseCaseSerializer

    authentication_classes = [
        SessionAuthentication,
        BasicAuthentication
    ]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = DiseaseCase.objects.select_related(
            "patient",
            "diagnosis"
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
        disease_case = self.get_object()

        if disease_case.is_archived:
            return Response(
                {"detail": "Случай заболевания уже находится в архиве."},
                status=status.HTTP_400_BAD_REQUEST
            )

        disease_case.is_archived = True
        disease_case.save(update_fields=["is_archived"])

        return Response({
            "detail": "Случай заболевания перемещён в архив."
        })

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        disease_case = self.get_object()

        if not disease_case.is_archived:
            return Response(
                {"detail": "Случай заболевания уже активен."},
                status=status.HTTP_400_BAD_REQUEST
            )

        disease_case.is_archived = False
        disease_case.save(update_fields=["is_archived"])

        return Response({
            "detail": "Случай заболевания восстановлен."
        })

    def destroy(self, request, *args, **kwargs):
        return Response(
            {
                "detail": (
                    "Физическое удаление случаев заболеваний запрещено. "
                    "Используйте архивирование."
                )
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )
