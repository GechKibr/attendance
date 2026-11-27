import keyring
import keyring.errors

from app.utils.exceptions import DeviceCredentialError

SERVICE_NAME = "attendance-kiosk"


class SecureStorage:
    """Store the device key in the user's OS keyring, never in application files."""

    def get_device_key(self, device_id: str) -> str | None:
        if not device_id:
            return None
        try:
            return keyring.get_password(SERVICE_NAME, device_id)
        except Exception as exc:
            raise DeviceCredentialError("Unable to access the system keyring.") from exc

    def set_device_key(self, device_id: str, api_key: str) -> None:
        if not device_id or not api_key.strip():
            raise DeviceCredentialError("Device ID and API key are required.")
        try:
            keyring.set_password(SERVICE_NAME, device_id, api_key.strip())
        except Exception as exc:
            raise DeviceCredentialError("Unable to store the device key securely.") from exc

    def delete_device_key(self, device_id: str) -> None:
        try:
            keyring.delete_password(SERVICE_NAME, device_id)
        except keyring.errors.PasswordDeleteError:
            return
        except Exception as exc:
            raise DeviceCredentialError("Unable to remove the device key.") from exc
