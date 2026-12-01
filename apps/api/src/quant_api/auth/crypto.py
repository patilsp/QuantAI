"""Application-level envelope encryption for user_credentials_vault."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class VaultCipher:
    """Fernet (AES-128-CBC + HMAC-SHA256) cipher keyed from QUANT_VAULT_MASTER_KEY."""

    def __init__(self, master_key: str) -> None:
        if len(master_key.strip()) < 16:
            raise ValueError("Vault master key must be at least 16 characters.")
        digest = hashlib.sha256(master_key.encode("utf-8")).digest()
        fernet_key = base64.urlsafe_b64encode(digest)
        self._fernet = Fernet(fernet_key)

    def encrypt(self, plaintext: str) -> bytes:
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        try:
            return self._fernet.decrypt(ciphertext).decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("Failed to decrypt vault credential.") from exc
