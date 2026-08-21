"""Columns whose value is encrypted before it reaches the database.

A stolen database dump or a curious query shows only ciphertext. The keys come from the
environment (AWS KMS and Secrets Manager in production), newest first: new values use the
first key and old values can still be read with the others, which is how keys get rotated.
"""

from functools import lru_cache

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import models


@lru_cache
def _cipher(keys):
    return MultiFernet([Fernet(key) for key in keys])


def cipher():
    return _cipher(tuple(settings.FIELD_ENCRYPTION_KEYS))


class EncryptedTextField(models.TextField):
    """Can't be searched or sorted by, because the same text encrypts differently each time."""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return None if value is None else cipher().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        return None if value is None else cipher().decrypt(value.encode()).decode()
