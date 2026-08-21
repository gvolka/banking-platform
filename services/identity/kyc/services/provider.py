"""The identity check. A real provider (Onfido, Sumsub...) would sit behind the same function."""

import uuid
from dataclasses import dataclass, field

from kyc.models import CustomerProfile

Status = CustomerProfile.Status


@dataclass(frozen=True)
class Result:
    outcome: str
    reasons: list = field(default_factory=list)
    reference: str = field(default_factory=lambda: uuid.uuid4().hex)
    provider: str = "mock"


def check_identity(*, full_name, date_of_birth, address):
    """A stand-in that decides on the surname, so every outcome can be shown in a demo."""
    surname = full_name.split()[-1].lower()
    if surname == "decline":
        return Result(Status.REJECTED, ["document_not_genuine"])
    if surname == "review":
        return Result(Status.IN_REVIEW, ["photo_unclear"])
    return Result(Status.APPROVED)
