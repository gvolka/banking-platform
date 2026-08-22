"""A stand-in for a sanctions screening service. Every name on this list is made up."""

import unicodedata
from difflib import SequenceMatcher

WATCHLIST = ["Viktor Blackwood", "Mara Ironside", "Desmond Crowe"]
CLOSE_ENOUGH = 0.85


def is_possible_match(full_name):
    """Near misses count too: a spelling change shouldn't be enough to get past the check."""
    name = _simplify(full_name)
    return any(
        SequenceMatcher(None, name, _simplify(listed)).ratio() >= CLOSE_ENOUGH
        for listed in WATCHLIST
    )


def _simplify(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    # Sorted, so "Blackwood Viktor" is the same as "Viktor Blackwood"
    return " ".join(sorted(plain.lower().split()))
