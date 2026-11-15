#!/usr/bin/env python3
import getpass
import sys
from pathlib import Path

# Support execution as `python scripts/store_device_key.py` from the kiosk root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.storage.secure_storage import SecureStorage


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: uv run python scripts/store_device_key.py DEVICE_ID")
        return 2
    device_id = sys.argv[1]
    api_key = getpass.getpass("Device API key: ")
    SecureStorage().set_device_key(device_id, api_key)
    print(f"Stored the API key securely for device {device_id}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
