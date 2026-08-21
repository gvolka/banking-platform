from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from users.views import CurrentUserAPI, validated

from kyc.models import CustomerProfile
from kyc.serializers import ProfileSerializer, SubmitKycSerializer
from kyc.services import onboarding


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
