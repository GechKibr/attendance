import os

from app.storage.secure_storage import SecureStorage
from app.utils.exceptions import DeviceCredentialError


class DeviceAuth:
    def __init__(
        self, device_id: str, storage: SecureStorage | None = None
    ) -> None:
        self.device_id = device_id
        self.storage = storage or SecureStorage()

    def api_key(self) -> str:
        key = self.storage.get_device_key(self.device_id)
        if not key:
            # This fallback is intended for local development only. Production
            # deployments should provision the key through the system keyring.
            key = os.getenv("KIOSK_DEVICE_API_KEY")
        if not key:
            raise DeviceCredentialError(
                "No device API key is configured. Store the key in the system keyring."
            )
        return key

    def replace_api_key(self, api_key: str) -> None:
        self.storage.set_device_key(self.device_id, api_key)
