from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
LOCKBOX_PATH = Path(
    os.getenv("SOPHIE_LOCKBOX_PATH", str(BASE_DIR / "sophie_secrets.dpapi"))
)


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_ulong),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _protect(data: bytes) -> bytes:
    source = ctypes.create_string_buffer(data)
    source_blob = _DataBlob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte)))
    output = _DataBlob()
    result = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(source_blob),
        None,
        None,
        None,
        None,
        0x01,
        ctypes.byref(output),
    )
    if not result:
        raise OSError(ctypes.get_last_error(), "Windows DPAPI encryption failed")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(output.pbData)


def _unprotect(data: bytes) -> bytes:
    source = ctypes.create_string_buffer(data)
    source_blob = _DataBlob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte)))
    output = _DataBlob()
    result = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(source_blob),
        None,
        None,
        None,
        None,
        0x01,
        ctypes.byref(output),
    )
    if not result:
        raise OSError(ctypes.get_last_error(), "Windows DPAPI decryption failed")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(output.pbData)


def _load() -> dict[str, str]:
    if not LOCKBOX_PATH.exists():
        return {}
    plaintext = _unprotect(LOCKBOX_PATH.read_bytes())
    value = json.loads(plaintext.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Lockbox contents are not a dictionary")
    return {str(key): str(secret) for key, secret in value.items()}


def _save(secrets: dict[str, str]) -> None:
    LOCKBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    encrypted = _protect(json.dumps(secrets, sort_keys=True).encode("utf-8"))
    temp_path = LOCKBOX_PATH.with_suffix(".tmp")
    temp_path.write_bytes(encrypted)
    temp_path.replace(LOCKBOX_PATH)


def set_secret(name: str, value: str) -> None:
    name = name.strip()
    if not name or not value:
        raise ValueError("Secret name and value are required")
    secrets = _load()
    secrets[name] = value
    _save(secrets)


def get_secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    return _load().get(name, "")


def has_secret(name: str) -> bool:
    return bool(get_secret(name))


def delete_secret(name: str) -> bool:
    secrets = _load()
    if name not in secrets:
        return False
    del secrets[name]
    _save(secrets)
    return True


def list_secret_names() -> list[str]:
    return sorted(_load())


def lockbox_status() -> dict[str, Any]:
    return {
        "path": str(LOCKBOX_PATH),
        "exists": LOCKBOX_PATH.exists(),
        "secret_names": list_secret_names(),
    }


def main() -> int:
    import argparse
    import getpass

    parser = argparse.ArgumentParser(description="Sophie encrypted secret lockbox")
    parser.add_argument("action", choices=["set", "delete", "list"])
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()

    if args.action == "list":
        print("\n".join(list_secret_names()))
        return 0
    if not args.name:
        parser.error("name is required")
    if args.action == "delete":
        print("deleted" if delete_secret(args.name) else "not found")
        return 0

    value = getpass.getpass(f"{args.name}: ")
    set_secret(args.name, value)
    print(f"{args.name} stored in encrypted lockbox")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
