"""Check the public v1 catalog."""

import json
from pathlib import Path
import unittest


DATA = Path(__file__).resolve().parents[1] / "data" / "v1"
COUNTS = {
    "bubble-teas": 50, "categories": 10, "allergens": 5,
    "sizes": 2, "milks": 4, "toppings": 8,
}


def read_public(name):
    return (DATA / f"{name}.json").read_bytes()


class PublicCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = {name: json.loads(read_public(name)) for name in COUNTS}
        cls.drinks = {d["id"]: d for d in cls.catalog["bubble-teas"]}

    def test_counts_and_order(self):
        for name, count in COUNTS.items():
            ids = [row["id"] for row in self.catalog[name]]
            self.assertEqual(len(ids), count, name)
            self.assertEqual(ids, sorted(set(ids)), name)
        self.assertEqual([(s["id"], s["code"]) for s in self.catalog["sizes"]],
                         [(1, "M"), (2, "L")])

    def test_restoration_and_exclusions(self):
        self.assertEqual(set(self.drinks), set(range(1, 56)) - {3, 19, 20, 54, 55})
        self.assertEqual(self.drinks[1]["name"], "Té con Leche Clásico")
        self.assertEqual(self.drinks[1]["description"], "Clásico té negro con leche.")
        for drink in self.drinks.values():
            self.assertIsNone(drink["imageUrl"])

    def test_categories(self):
        names = {c["id"]: c["name"] for c in self.catalog["categories"]}
        self.assertEqual(set(names), set(range(1, 12)) - {8})
        self.assertEqual(names[6], "Especiales")
        self.assertEqual(names[10], "Fruit Tea")
        for key, drink in self.drinks.items():
            self.assertIn(drink["categoryId"], names)
            if 21 <= key <= 30:
                self.assertEqual(drink["categoryId"], 6)

    def test_allergens_and_flags(self):
        names = {a["id"]: a["name"] for a in self.catalog["allergens"]}
        self.assertEqual(names, {1: "Lácteo", 2: "Gluten", 3: "Soja", 4: "Frutos secos", 6: "Cacahuetes"})
        for key in (10, 11, 12, 26, 28, 34, 36, 38, 39, 43, 44):
            self.assertIn(1, self.drinks[key]["allergenIds"])
        self.assertIn(4, self.drinks[21]["allergenIds"])
        for key in (28, 39):
            self.assertIs(self.drinks[key]["hasCaffeine"], True)
        for drink in self.drinks.values():
            ids = drink["allergenIds"]
            self.assertEqual(ids, sorted(set(ids)))
            self.assertTrue(set(ids) <= names.keys())
            if 1 in ids:
                self.assertIs(drink["isVegan"], False)
        self.assertEqual(sum(len(d["allergenIds"]) for d in self.drinks.values()), 41)

    def test_ingredient_mentions_match_allergens_and_flags(self):
        for key, drink in self.drinks.items():
            text = f"{drink['name']} {drink['description']}".casefold()
            if any(word in text for word in ("leche", "yakult", "nata", "queso")):
                with self.subTest(drink_id=key):
                    self.assertIn(1, drink["allergenIds"])
                    self.assertIs(drink["isVegan"], False)
            if "cacahuete" in text:
                self.assertIn(6, drink["allergenIds"], key)

    def test_available_sizes_and_amounts(self):
        sizes = {s["id"] for s in self.catalog["sizes"]}
        amounts = []
        for drink in self.drinks.values():
            ids = [p["sizeId"] for p in drink["prices"]]
            self.assertTrue(ids)
            self.assertEqual(ids, sorted(set(ids)))
            self.assertTrue(set(ids) <= sizes)
            amounts.extend(p["price"] for p in drink["prices"])
        self.assertEqual(len(amounts), 85)
        for resource in ("milks", "toppings"):
            amounts.extend(row["extraPrice"] for row in self.catalog[resource])
        self.assertEqual(len(amounts), 97)
        for value in amounts:
            self.assertRegex(value, r"^[0-9]+[.][0-9]{2}\Z")
