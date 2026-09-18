from django.conf import settings
from django.utils import timezone
from ledgerly_common.errors import DomainError
from ledgerly_common.http import Refused, ServiceClient, Unavailable
from users.serializers import UserSerializer

from kyc.models import CustomerProfile
from kyc.serializers import ProfileSerializer


class ExportUnavailable(DomainError):
    status_code = 503
    default_code = "export_unavailable"
    default_detail = "We couldn't collect all of your data. Please try again later."


def export_everything(user, authorization):
    """Everything we hold about a person, which the GDPR gives them the right to ask for.

    The other services are asked with the customer's own token, so this can never return more
    than they were allowed to see anyway. Half an export would be misleading, so it's all or
    nothing.
    """
    profile = CustomerProfile.objects.filter(user=user).first()
    everything = {
        "exported_at": timezone.now(),
        "login": UserSerializer(user).data,
        "identity_check": ProfileSerializer(profile).data if profile else None,
    }
    for name, url in settings.EXPORT_FROM.items():
        try:
            client = ServiceClient(name, url)
            everything |= client.get("/v1/me/export", headers={"Authorization": authorization})
        except (Refused, Unavailable):
            raise ExportUnavailable() from None
    return everything
