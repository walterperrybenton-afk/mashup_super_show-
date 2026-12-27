from __future__ import annotations

import json
import webbrowser
from pathlib import Path

import secret_lockbox

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = BASE_DIR / "api_registry.json"
STATE_PATH = BASE_DIR / "api_registry_state.json"


def load_registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def scan_registry() -> dict:
    registry = load_registry()
    sources = []
    for source in registry["sources"]:
        updated = dict(source)
        if source["status"] == "not_created":
            updated["status"] = "not_created"
        elif not source["required_secrets"]:
            updated["status"] = "ready"
        elif all(secret_lockbox.has_secret(name) for name in source["required_secrets"]):
            updated["status"] = "ready"
        else:
            updated["status"] = "key_missing"
            updated["missing_secrets"] = [
                name
                for name in source["required_secrets"]
                if not secret_lockbox.has_secret(name)
            ]
        sources.append(updated)

    state = {
        "updated_at": registry["updated_at"],
        "sources": sources,
        "archived": registry["archived"],
    }
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def find_usable_apis() -> list[dict]:
    state = scan_registry()
    return [
        source
        for source in state["sources"]
        if source["status"] in {"ready", "key_missing"}
    ]


def open_setup_page(name: str) -> bool:
    registry = load_registry()
    source = next(
        (item for item in registry["sources"] if item["name"].lower() == name.lower()),
        None,
    )
    if not source or not source["setup_url"]:
        return False
    webbrowser.open(source["setup_url"])
    return True


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Sophie API registry scanner")
    parser.add_argument("action", choices=["scan", "open"])
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()

    if args.action == "scan":
        state = scan_registry()
        for source in state["sources"]:
            print(f"{source['name']}: {source['status']}")
        return 0

    if not args.name or not open_setup_page(args.name):
        parser.error("unknown API source or no setup page")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
