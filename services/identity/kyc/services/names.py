"""Confirmation of Payee: does the name someone typed match who the account belongs to?"""

from difflib import SequenceMatcher

from kyc.models import CustomerProfile
from kyc.services.sanctions import simplify

CLOSE = 0.8


def match_name(user_id, typed):
    """Returns (result, name). The real name is only given away when they nearly had it,
    the same as at UK banks, so this can't be used to look up strangers."""
    profile = CustomerProfile.objects.filter(user_id=user_id).first()
    if profile is None:
        return "unavailable", ""
    real, typed = simplify(profile.full_name), simplify(typed)
    if real == typed:
        return "match", ""
    if SequenceMatcher(None, real, typed).ratio() >= CLOSE:
        return "close_match", profile.full_name
    return "no_match", ""
