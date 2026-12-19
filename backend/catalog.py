"""Load the public v1 catalog from the repository at startup."""

import json
from pathlib import Path

from jsonschema import ValidationError, validate

DATA = Path(__file__).resolve().parents[1] / "data" / "v1"
RESOURCES = ("bubble-teas", "categories", "allergens", "sizes", "milks", "toppings")


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Cannot load {path}: {exc}") from exc


def load_catalog() -> dict[str, list[dict]]:
    catalog = {}
    for resource in RESOURCES:
        path = DATA / f"{resource}.json"
        rows = read_json(path)
        schema = read_json(DATA / "schemas" / f"{resource}.schema.json")
        try:
            validate(rows, schema)
        except ValidationError as exc:
            raise RuntimeError(f"Invalid {path} at {exc.json_path}: {exc.message}") from exc
        if len({row["id"] for row in rows}) != len(rows):
            raise RuntimeError(f"Duplicate IDs in {path}")
        if resource == "bubble-teas":
            for drink in rows:
                drink["prices"].sort(key=lambda price: price["sizeId"])
                drink["allergenIds"].sort()
        catalog[resource] = sorted(rows, key=lambda row: row["id"])
    return catalog
