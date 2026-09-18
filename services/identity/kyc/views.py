from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from ledgerly_common.service_auth import InternalAPI
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from users.views import CurrentUserAPI, validated

from kyc.models import CustomerProfile
from kyc.serializers import (
    NameMatchSerializer,
    NameSerializer,
    ProfileSerializer,
    SubmitKycSerializer,
)
from kyc.services import onboarding
from kyc.services.export import export_everything
from kyc.services.names import match_name


class KycView(CurrentUserAPI, APIView):
    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        profile = get_object_or_404(CustomerProfile, user=self.current_user())
        return Response(ProfileSerializer(profile).data)

    @extend_schema(request=SubmitKycSerializer, responses={201: ProfileSerializer})
    def post(self, request):
        """Refresh the session afterwards to get a token with the new status in it."""
        details = validated(SubmitKycSerializer, request)
        profile = onboarding.submit(self.current_user(), **details)
        return Response(ProfileSerializer(profile).data, status=status.HTTP_201_CREATED)


class NameMatchView(InternalAPI, APIView):
    @extend_schema(request=NameSerializer, responses=NameMatchSerializer)
    def post(self, request, user_id):
        result, name = match_name(user_id, validated(NameSerializer, request)["name"])
        return Response({"result": result, "name": name})


class ExportView(CurrentUserAPI, APIView):
    @extend_schema(responses=dict)
    def get(self, request):
        everything = export_everything(self.current_user(), request.headers["Authorization"])
        download = {"Content-Disposition": 'attachment; filename="ledgerly-my-data.json"'}
        return Response(everything, headers=download)
