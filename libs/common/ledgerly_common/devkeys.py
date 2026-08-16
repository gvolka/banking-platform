"""Makes the token signing key pair for local use: python -m ledgerly_common.devkeys DIR

Real environments get theirs from a secrets manager instead.
"""

import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def make_key_pair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private.decode(), public.decode()


def main(private_dir, public_dir):
    private_file, public_file = Path(private_dir, "jwt.pem"), Path(public_dir, "jwt.pub.pem")
    if private_file.exists() and public_file.exists():
        return
    private, public = make_key_pair()
    private_file.write_text(private)
    public_file.write_text(public)
    private_file.chmod(0o444)  # in its own volume, mounted only in Identity


if __name__ == "__main__":
    main(*sys.argv[1:])
