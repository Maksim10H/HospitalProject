
from rest_framework import serializers
from .models import ExaminationType, Examination


class ExaminationTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExaminationType
        fields = ["id", "name", "description"]


class ExaminationSerializer(serializers.ModelSerializer):
    examination_type_name = serializers.CharField(
        source="examination_type.name",
        read_only=True
    )

    class Meta:
        model = Examination
        fields = [
            "id",
            "patient",
            "disease_case",
            "examination_type",
            "examination_type_name",
            "examination_date",
            "method",
            "result",
            "result_details",
            "bacteriological_result",
            "drug_sensitivity",
            "notes",
            "is_archived",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "is_archived",
        ]

    def validate(self, attrs):
        patient = attrs.get(
            "patient",
            getattr(self.instance, "patient", None)
        )

        disease_case = attrs.get(
            "disease_case",
            getattr(self.instance, "disease_case", None)
        )

        if (
            disease_case
            and patient
            and disease_case.patient_id != patient.id
        ):
            raise serializers.ValidationError({
                "disease_case": (
                    "Этот случай заболевания принадлежит другому пациенту."
                )
            })

        return attrs
