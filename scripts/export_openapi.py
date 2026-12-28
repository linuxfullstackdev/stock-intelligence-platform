"""Write the API description that the frontend types are generated from, or check it (E6).

Run from `backend/` with its virtual environment active:
    python ../scripts/export_openapi.py          # update frontend/openapi.json
    python ../scripts/export_openapi.py --check  # fail if it is out of date
"""

import json
import sys
from pathlib import Path

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings

TARGET = Path(__file__).resolve().parents[1] / "frontend" / "openapi.json"


def render() -> str:
    """Build the schema from fixed settings, so a local .env cannot change it."""
    settings = Settings(_env_file=None, environment="test")  # type: ignore[call-arg]
    return json.dumps(create_app(settings=settings).openapi(), indent=2, sort_keys=True) + "\n"


def main(arguments: list[str]) -> int:
    schema = render()
    if "--check" not in arguments:
        TARGET.write_text(schema, encoding="utf-8")
        print(f"Wrote {TARGET}")
        return 0
    if TARGET.exists() and TARGET.read_text(encoding="utf-8") == schema:
        print("frontend/openapi.json matches the backend.")
        return 0
    print("frontend/openapi.json is out of date. See docs/tasks/frontend-stack.md.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
