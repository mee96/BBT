"""Check the public catalog and, when available, its reconciled source."""

import json
import unittest

from scripts import clean_catalog as clean


COUNTS = {
    "bubble-teas": 50, "categories": 10, "allergens": 5,
    "sizes": 2, "milks": 4, "toppings": 8,
}


def read_public(name):
    return (clean.DATA / f"{name}.json").read_bytes()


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


@unittest.skipUnless((clean.DATA / "raw").is_dir(), "Local export required")
class RawComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = clean.load_raw()
        cls.drinks = {d["id"]: d for d in json.loads(read_public("bubble-teas"))}

    def test_drink_fields(self):
        for row in self.raw["bubbletea"]:
            key = row["bubbletea_id"]
            if key not in self.drinks:
                continue
            drink = self.drinks[key]
            if key != 1:
                self.assertEqual(row["active"], 1)
                self.assertEqual(drink["name"], row["nombre"])
                self.assertEqual(drink["description"], row["descripcion"])
            category = row["categoria_id"]
            self.assertEqual(drink["categoryId"], 6 if category == 8 else category)
            caffeine = True if key in (28, 39) else bool(row["tiene_cafeina"])
            self.assertIs(drink["hasCaffeine"], caffeine)
            self.assertIs(drink["isHotAvailable"], bool(row["disponible_caliente"]))
            non_vegan = key in (10, 11, 12, 28, 36, 43, 44)
            self.assertIs(drink["isVegan"], False if non_vegan else bool(row["es_vegano"]))

    def test_exact_links_and_prices(self):
        self.assertCountEqual(
            [(key, a) for key, d in self.drinks.items() for a in d["allergenIds"]],
            [(r["bubbletea_id"], r["alergeno_id"]) for r in self.raw["bubbletea_alergeno"]
             if r["bubbletea_id"] in self.drinks and r["alergeno_id"] != 5]
            + [(10, 1), (11, 1), (12, 1), (21, 4), (26, 1), (34, 1), (36, 6), (38, 1), (39, 1)],
        )
        self.assertCountEqual(
            [(key, p["sizeId"], p["price"]) for key, d in self.drinks.items()
             for p in d["prices"]],
            [(r["bubbletea_id"], r["tamano_id"], r["precio"])
             for r in self.raw["bubbletea_tamano"]
             if r["bubbletea_id"] in self.drinks and r["disponible"] == 1],
        )
        for source, resource in (("tipo_leche", "milks"), ("topping", "toppings")):
            self.assertCountEqual(
                [(r["id"], r["name"], r["extraPrice"]) for r in json.loads(read_public(resource))],
                [(r[source + "_id"], r["nombre"], r["precio_extra"]) for r in self.raw[source]],
            )

    def test_deterministic_generation(self):
        reversed_rows = {name: rows[::-1] for name, rows in self.raw.items()}
        regenerated = clean.build_catalog(reversed_rows)
        self.assertEqual(regenerated.keys(), COUNTS.keys())
        for name, rows in regenerated.items():
            self.assertEqual(clean.encode(rows), read_public(name).replace(b"\r\n", b"\n"), name)
