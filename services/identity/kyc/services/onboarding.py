from dataclasses import replace

from django.db import IntegrityError, transaction
from ledgerly_common.errors import DomainError
from ledgerly_common.outbox.events import emit

from kyc.models import CustomerProfile, KycCheck
from kyc.services import provider, sanctions


class AlreadySubmitted(DomainError):
    status_code = 409
    default_code = "kyc_already_submitted"
    default_detail = "Your details were already sent."


def submit(user, *, full_name, date_of_birth, address):
    details = {
        "full_name": " ".join(full_name.split()),
        "date_of_birth": date_of_birth.isoformat(),
        "address": address,
    }
    if CustomerProfile.objects.filter(user=user).exists():
        raise AlreadySubmitted()
    result = provider.check_identity(**details)
    risk = CustomerProfile.Risk.LOW
    if sanctions.is_possible_match(details["full_name"]):
        # Never decided by a machine alone: a person has to look, whatever the provider said
        risk = CustomerProfile.Risk.HIGH
        result = replace(
            result,
            outcome=CustomerProfile.Status.IN_REVIEW,
            reasons=[*result.reasons, "possible_sanctions_match"],
        )
    try:
        with transaction.atomic():
            profile = CustomerProfile.objects.create(
                user=user, kyc_status=result.outcome, risk_rating=risk, **details
            )
            _record(profile, result)
            announce(profile)
    except IntegrityError:
        raise AlreadySubmitted() from None
    return profile


def status_of(user):
    """Goes into the access token, so other services know without having to ask."""
    profile = CustomerProfile.objects.filter(user=user).only("kyc_status").first()
    return profile.kyc_status if profile else "not_started"


def announce(profile):
    name = {
        CustomerProfile.Status.APPROVED: "UserVerified",
        CustomerProfile.Status.REJECTED: "UserRejected",
        CustomerProfile.Status.IN_REVIEW: "UserInReview",
    }[profile.kyc_status]
    emit(name, profile.user_id)


def _record(profile, result):
    KycCheck.objects.create(
        profile=profile,
        provider=result.provider,
        provider_reference=result.reference,
        outcome=result.outcome,
        reasons=result.reasons,
    )
