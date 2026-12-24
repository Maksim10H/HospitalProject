
from django.db import transaction
from rest_framework import serializers

from .models import Patient, PatientAddress


class PatientAddressSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = PatientAddress
        fields = (
            "id",
            "address_type",
            "region",
            "district",
            "locality",
            "street",
            "house",
            "building",
            "apartment",
            "full_address",
        )


class PatientSerializer(serializers.ModelSerializer):
    addresses = PatientAddressSerializer(many=True, required=False)

    class Meta:
        model = Patient
        fields = (
            "id",
            "last_name",
            "first_name",
            "patronymic",
            "birth_date",
            "sex",
            "workplace",
            "is_archived",
            "addresses",
        )

    @transaction.atomic
    def create(self, validated_data):
        addresses_data = validated_data.pop("addresses", [])
        patient = Patient.objects.create(**validated_data)

        for address_data in addresses_data:
            address_data.pop("id", None)
            PatientAddress.objects.create(
                patient=patient,
                **address_data
            )

        return patient

    @transaction.atomic
    def update(self, instance, validated_data):
        addresses_data = validated_data.pop("addresses", None)

        for field, value in validated_data.items():
            setattr(instance, field, value)

        instance.save()

        if addresses_data is not None:
            for address_data in addresses_data:
                address_id = address_data.pop("id", None)

                if address_id:
                    address = PatientAddress.objects.get(
                        id=address_id,
                        patient=instance
                    )
                    for field, value in address_data.items():
                        setattr(address, field, value)
                    address.save()
                else:
                    PatientAddress.objects.create(
                        patient=instance,
                        **address_data
                    )

        return instance
