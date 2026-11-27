import logging
import os

from app.storage.secure_storage import SecureStorage
from app.utils.exceptions import DeviceCredentialError

logger = logging.getLogger(__name__)


class DeviceAuth:
    def __init__(
        self, device_id: str, storage: SecureStorage | None = None
    ) -> None:
        self.device_id = device_id
        self.storage = storage or SecureStorage()

    def api_key(self) -> str:
        key = self.storage.get_device_key(self.device_id)
        if not key:
            # Local development fallback only. Production deployments should
            # provision the key with scripts/store_device_key.py.
            key = os.getenv("KIOSK_DEVICE_API_KEY")
            if key:
                logger.warning(
                    "Using KIOSK_DEVICE_API_KEY from the environment; "
                    "store the key in the system keyring for production"
                )
        if not key:
            raise DeviceCredentialError(
                "No device API key is configured. Store the key in the system keyring."
            )
        return key

    def replace_api_key(self, api_key: str) -> None:
        self.storage.set_device_key(self.device_id, api_key)
