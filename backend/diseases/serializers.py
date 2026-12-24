
from rest_framework import serializers
from .models import Diagnosis, DiseaseCase


class DiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = Diagnosis
        fields = ["id", "code", "name", "description"]


class DiseaseCaseSerializer(serializers.ModelSerializer):
    diagnosis_name = serializers.CharField(
        source="diagnosis.name",
        read_only=True,
        default=None
    )
    diagnosis_code = serializers.CharField(
        source="diagnosis.code",
        read_only=True,
        default=None
    )

    class Meta:
        model = DiseaseCase
        fields = [
            "id",
            "patient",
            "diagnosis",
            "diagnosis_name",
            "diagnosis_code",
            "case_type",
            "status",
            "detection_date",
            "confirmation_date",
            "registration_date",
            "detection_place",
            "detection_method",
            "disease_localization",
            "decay_present",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
