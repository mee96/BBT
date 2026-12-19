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


def validate_relationships(catalog: dict[str, list[dict]]) -> None:
    categories = {row["id"] for row in catalog["categories"]}
    allergens = {row["id"] for row in catalog["allergens"]}
    sizes = {row["id"] for row in catalog["sizes"]}

    for drink in catalog["bubble-teas"]:
        resource = f"bubble-teas.json drink {drink['id']}"
        if drink["categoryId"] not in categories:
            raise RuntimeError(f"{resource}: unknown categoryId {drink['categoryId']}")
        for allergen_id in drink["allergenIds"]:
            if allergen_id not in allergens:
                raise RuntimeError(f"{resource}: unknown allergenId {allergen_id}")

        # The schema already requires unique allergen IDs and at least one price.
        priced_sizes = set()
        for price in drink["prices"]:
            size_id = price["sizeId"]
            if size_id not in sizes:
                raise RuntimeError(f"{resource}: unknown sizeId {size_id}")
            if size_id in priced_sizes:
                raise RuntimeError(f"{resource}: duplicate sizeId {size_id}")
            priced_sizes.add(size_id)


def load_catalog() -> dict[str, list[dict]]:
    catalog = {}
    for resource in RESOURCES:
        path = DATA / f"{resource}.json"
        rows = read_json(path)
        schema = read_json(DATA / "schemas" / f"{resource}.schema.json")
        try:
            validate(rows, schema)
        except ValidationError as exc:
            location = str(path)
            if resource == "bubble-teas" and exc.path:
                row = rows[exc.path[0]]
                if isinstance(row, dict) and "id" in row:
                    location += f" drink {row['id']}"
            raise RuntimeError(f"Invalid {location} at {exc.json_path}: {exc.message}") from exc
        if len({row["id"] for row in rows}) != len(rows):
            raise RuntimeError(f"Duplicate IDs in {path}")
        if resource == "bubble-teas":
            for drink in rows:
                drink["prices"].sort(key=lambda price: price["sizeId"])
                drink["allergenIds"].sort()
        catalog[resource] = sorted(rows, key=lambda row: row["id"])
    validate_relationships(catalog)
    return catalog
