"""Generate the public v1 OpenAPI snapshot from the application."""

import json
from pathlib import Path

from main import app


SNAPSHOT = Path(__file__).with_name("openapi.v1.snapshot.json")
SCHEMA_PREFIX = "#/components/schemas/"


def build_snapshot():
    spec = app.openapi()
    paths = {path: item for path, item in spec["paths"].items() if path.startswith("/v1/")}
    schemas = {}

    def collect(value):
        if isinstance(value, list):
            for item in value:
                collect(item)
        elif isinstance(value, dict):
            ref = value.get("$ref", "")
            if ref.startswith(SCHEMA_PREFIX):
                name = ref.removeprefix(SCHEMA_PREFIX)
                if name not in schemas:
                    schemas[name] = spec["components"]["schemas"][name]
                    collect(schemas[name])
            for item in value.values():
                collect(item)

    collect(paths)
    return {"paths": paths, "components": {"schemas": schemas}}


if __name__ == "__main__":
    document = json.dumps(build_snapshot(), ensure_ascii=False, sort_keys=True, indent=2)
    SNAPSHOT.write_text(document + "\n", encoding="utf-8", newline="\n")
