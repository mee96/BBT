#!/usr/bin/env python3
"""Build the six public v1 arrays from the reconciled local export."""

import json
from pathlib import Path
import re


DATA = Path(__file__).resolve().parents[1] / "data" / "v1"
TABLES = (
    "bubbletea", "categoria", "alergenos", "tamano", "tipo_leche", "topping",
    "bubbletea_alergeno", "bubbletea_tamano",
)
EXCLUDED = {19, 20, 54, 55}
PEANUT_ID = 6
ADDED_ALLERGENS = {10: 1, 11: 1, 12: 1, 21: 4, 26: 1, 34: 1, 36: PEANUT_ID, 38: 1, 39: 1}
CAFFEINATED = {28, 39}
NON_VEGAN = {10, 11, 12, 28, 36, 43, 44}


def load_raw():
    return {
        name: json.loads((DATA / "raw" / f"{name}.json").read_bytes())
        for name in TABLES
    }


def amount(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+[.][0-9]{2}", value):
        raise ValueError(f"Invalid decimal string: {value!r}")
    return value


def flag(value):
    if value not in (0, 1):
        raise ValueError(f"Invalid catalog flag: {value!r}")
    return bool(value)


def extras(rows, key):
    return [
        {"id": row[key], "name": row["nombre"], "extraPrice": amount(row["precio_extra"])}
        for row in rows
    ]


def build_catalog(raw):
    categories = [
        {
            "id": row["categoria_id"],
            "name": "Fruit Tea" if row["categoria_id"] == 10 else row["nombre"],
            "nameZh": row["nombre_zh"],
        }
        for row in raw["categoria"] if row["categoria_id"] != 8
    ]
    allergens = [
        {"id": row["alergeno_id"], "name": row["nombre"]}
        for row in raw["alergenos"] if row["alergeno_id"] != 5
    ]
    allergens.append({"id": PEANUT_ID, "name": "Cacahuetes"})
    sizes = [
        {"id": row["tamano_id"], "code": row["codigo"], "name": row["nombre"]}
        for row in raw["tamano"]
    ]

    drinks = []
    for row in raw["bubbletea"]:
        key = row["bubbletea_id"]
        if key in EXCLUDED or (key != 1 and not flag(row["active"])):
            continue
        category = row["categoria_id"]
        drinks.append({
            "id": key,
            "name": "Té con Leche Clásico" if key == 1 else row["nombre"],
            "description": "Clásico té negro con leche." if key == 1 else row["descripcion"],
            "categoryId": 6 if category == 8 else category,
            "isHotAvailable": flag(row["disponible_caliente"]),
            "isVegan": False if key in NON_VEGAN else flag(row["es_vegano"]),
            "hasCaffeine": True if key in CAFFEINATED else flag(row["tiene_cafeina"]),
            "imageUrl": None,
            "allergenIds": [ADDED_ALLERGENS[key]] if key in ADDED_ALLERGENS else [],
            "prices": [],
        })

    published = {drink["id"]: drink for drink in drinks}
    for link in raw["bubbletea_alergeno"]:
        key = link["bubbletea_id"]
        if key in published and link["alergeno_id"] != 5:
            published[key]["allergenIds"].append(link["alergeno_id"])
    for link in raw["bubbletea_tamano"]:
        key = link["bubbletea_id"]
        if key in published and flag(link["disponible"]):
            published[key]["prices"].append({
                "sizeId": link["tamano_id"], "price": amount(link["precio"]),
            })

    catalog = {
        "bubble-teas": drinks,
        "categories": categories,
        "allergens": allergens,
        "sizes": sizes,
        "milks": extras(raw["tipo_leche"], "tipo_leche_id"),
        "toppings": extras(raw["topping"], "topping_id"),
    }
    ids = {}
    for name, items in catalog.items():
        ids[name] = {item["id"] for item in items}
        if len(ids[name]) != len(items):
            raise ValueError(f"Duplicate ID in {name}")
        items.sort(key=lambda item: item["id"])
    for drink in drinks:
        drink["allergenIds"].sort()
        drink["prices"].sort(key=lambda price: price["sizeId"])
        if drink["categoryId"] not in ids["categories"] or not drink["prices"]:
            raise ValueError(f"Missing category or price for drink {drink['id']}")
        links = {
            "sizes": [price["sizeId"] for price in drink["prices"]],
            "allergens": drink["allergenIds"],
        }
        for resource, keys in links.items():
            if len(set(keys)) != len(keys) or not set(keys) <= ids[resource]:
                raise ValueError(f"Invalid {resource} for drink {drink['id']}")
    return catalog


def encode(items):
    return (json.dumps(items, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


if __name__ == "__main__":
    for resource, items in build_catalog(load_raw()).items():
        path = DATA / f"{resource}.json"
        path.write_bytes(encode(items))
        print(f"{path.name}: {len(items)}")
