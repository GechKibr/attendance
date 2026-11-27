"""Store (or remove) the device API key in the system keyring.

    uv run python scripts/store_device_key.py
    uv run python scripts/store_device_key.py --device-id kiosk-01
    uv run python scripts/store_device_key.py --device-id kiosk-01 --delete
"""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings  # noqa: E402
from app.services.device_auth import DeviceAuth  # noqa: E402
from app.storage.preferences import KioskPreferences  # noqa: E402
from app.utils.exceptions import DeviceCredentialError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--device-id", help="Registered device ID (default: KIOSK_DEVICE_ID)")
    parser.add_argument("--delete", action="store_true", help="Remove the stored key")
    args = parser.parse_args()

    device_id = (args.device_id or Settings().device_id or input("Device ID: ")).strip()
    if not device_id:
        print("A device ID is required.", file=sys.stderr)
        return 2

    auth = DeviceAuth(device_id)
    try:
        if args.delete:
            auth.storage.delete_device_key(device_id)
            print(f"Removed the key for device '{device_id}'.")
            return 0
        api_key = getpass.getpass("Device API key (input hidden): ")
        auth.replace_api_key(api_key)
        KioskPreferences().set_value("device_id", device_id)
    except DeviceCredentialError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Key stored in the system keyring for device '{device_id}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
