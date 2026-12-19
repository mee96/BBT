from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

import catalog
from main import app
from database.connection import get_db
from schemas.v1 import BubbleTea
from pydantic import ValidationError

URL = "/v1/categories"
DRINKS = "/v1/bubble-teas"


class LoaderTests(unittest.TestCase):
    def load_with(self, resource, rows):
        read = catalog.read_json
        target = catalog.DATA / f"{resource}.json"
        with patch("catalog.read_json", side_effect=lambda p: rows if p == target else read(p)):
            return catalog.load_catalog()

    def test_duplicate_ids(self):
        for resource in catalog.RESOURCES:
            with self.subTest(resource=resource):
                row = catalog.read_json(catalog.DATA / f"{resource}.json")[0]
                duplicate = dict(row, name="Different name")
                with self.assertRaisesRegex(RuntimeError, f"Duplicate IDs in .*{resource}"):
                    self.load_with(resource, [row, duplicate])

    def test_invalid_drink_prices(self):
        drink = catalog.read_json(catalog.DATA / "bubble-teas.json")[0]
        for price in (4.50, "4.5", "4.500", "-1.00", "1e2", None):
            with self.subTest(price=price):
                row = dict(drink, prices=[{"sizeId": 1, "price": price}])
                with self.assertRaisesRegex(RuntimeError, r"Invalid .*bubble-teas.*prices"):
                    self.load_with("bubble-teas", [row])

    def test_missing_last_resource(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            shutil.copytree(catalog.DATA / "schemas", data / "schemas")
            for resource in catalog.RESOURCES:
                if resource != "toppings":
                    shutil.copy(catalog.DATA / f"{resource}.json", data)
            with patch.object(catalog, "DATA", data):
                with self.assertRaisesRegex(RuntimeError, "Cannot load .*toppings.json"):
                    catalog.load_catalog()

    def test_required_drink_fields_and_prices(self):
        drink = catalog.read_json(catalog.DATA / "bubble-teas.json")[0]
        for field in ("description", "imageUrl", "prices"):
            with self.subTest(field=field):
                row = drink.copy()
                if field == "prices":
                    row[field] = []
                else:
                    del row[field]
                with self.assertRaises(ValidationError) as error:
                    BubbleTea.model_validate(row)
                self.assertEqual(error.exception.errors()[0]["loc"], (field,))


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))

    def test_lists(self):
        for resource in catalog.RESOURCES:
            with self.subTest(resource=resource):
                response = self.client.get(f"/v1/{resource}")
                self.assertEqual(response.status_code, 200)
                source = catalog.DATA / f"{resource}.json"
                expected = json.loads(source.read_text("utf-8"))
                self.assertEqual(response.json(), sorted(expected, key=lambda row: row["id"]))

    def test_drink_details(self):
        drinks = self.client.get(DRINKS).json()
        self.assertEqual(len(drinks), 50)
        for drink in drinks:
            response = self.client.get(f"{DRINKS}/{drink['id']}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), drink)
            self.assertEqual(drink["allergenIds"], sorted(drink["allergenIds"]))
            sizes = [item["sizeId"] for item in drink["prices"]]
            self.assertEqual(sizes, sorted(sizes))
            for item in drink["prices"]:
                self.assertRegex(item["price"], r"^[0-9]+[.][0-9]{2}$")

    def test_excluded_drinks(self):
        for excluded in (3, 19, 20, 54, 55):
            self.assert_error(self.client.get(f"{DRINKS}/{excluded}"), 404, "notFound")

    def test_drink_normalization(self):
        row = dict(app.state.catalog["bubble-teas"][0], description=None, imageUrl=None,
                   allergenIds=[3, 1], prices=[{"sizeId": 2, "price": "5.00"},
                                              {"sizeId": 1, "price": "4.50"}])
        read = catalog.read_json
        with patch("catalog.read_json", side_effect=lambda path:
                   [row] if path.name == "bubble-teas.json" else read(path)):
            data = catalog.load_catalog()
        data["bubble-teas"][0]["stock"] = 10
        with patch.object(app.state, "catalog", data):
            result = self.client.get(DRINKS).json()[0]
        self.assertNotIn("stock", result)
        self.assertIsNone(result["description"])
        self.assertIsNone(result["imageUrl"])
        self.assertEqual(result["allergenIds"], [1, 3])
        self.assertEqual([p["price"] for p in result["prices"]], ["4.50", "5.00"])

    def test_random_precedence_and_empty_catalog(self):
        drinks = app.state.catalog["bubble-teas"]
        with patch("routers.v1_catalog.choice", return_value=drinks[-1]) as choose:
            response = self.client.get(DRINKS + "/random")
            choose.assert_called_once_with(drinks)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), drinks[-1])
        with patch.dict(app.state.catalog, {"bubble-teas": []}):
            self.assert_error(self.client.get(DRINKS + "/random"), 404, "notFound")

    def test_filters(self):
        original = deepcopy(app.state.catalog["bubble-teas"])
        fields = {"category": "categoryId", "hot": "isHotAvailable",
                  "vegan": "isVegan", "caffeine": "hasCaffeine"}
        combined = {key: original[0][field] for key, field in fields.items()}
        cases = [combined, {"category": 99999}, {"category": combined["category"]}]
        cases.extend({key: value} for key in ("hot", "vegan", "caffeine")
                     for value in (True, False))
        for params in cases:
            with self.subTest(params=params):
                expected = [d for d in original if all(
                    d[fields[key]] == value for key, value in params.items())]
                response = self.client.get(DRINKS, params=params)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), expected)
        self.assertEqual(app.state.catalog["bubble-teas"], original)

    def test_invalid_filters(self):
        for key in ("category", "hot", "vegan", "caffeine"):
            values = ("", "0", "-1", "1.0", "abc") if key == "category" else (
                "", "1", "0", "yes", "on", "True", "FALSE")
            for value in values:
                with self.subTest(key=key, value=value):
                    response = self.client.get(DRINKS, params={key: value})
                    self.assertIn(key, self.assert_error(response, 422, "invalidParameter"))

    def test_public_relationships(self):
        ids = {
            resource: {row["id"] for row in self.client.get(f"/v1/{resource}").json()}
            for resource in ("categories", "allergens", "sizes")
        }
        for drink in self.client.get(DRINKS).json():
            with self.subTest(drink=drink["id"]):
                self.assertIn(drink["categoryId"], ids["categories"])
                self.assertLessEqual(set(drink["allergenIds"]), ids["allergens"])
                self.assertEqual(len(set(drink["allergenIds"])), len(drink["allergenIds"]))
                sizes = [item["sizeId"] for item in drink["prices"]]
                self.assertLessEqual(set(sizes), ids["sizes"])
                self.assertEqual(len(sizes), len(set(sizes)))

    def test_disjoint_filters_and_invalid_combination(self):
        base = app.state.catalog["bubble-teas"][0]
        rows = [dict(base, id=1, isVegan=True, hasCaffeine=False),
                dict(base, id=2, isVegan=False, hasCaffeine=True)]
        with patch.dict(app.state.catalog, {"bubble-teas": rows}):
            response = self.client.get(DRINKS + "?vegan=true&caffeine=true")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), [])
            response = self.client.get(DRINKS + "?category=99999&hot=")
            self.assertIn("hot", self.assert_error(response, 422, "invalidParameter"))

    def test_openapi_error_and_price_contract(self):
        schemas = self.client.get("/openapi.json").json()["components"]["schemas"]
        error = schemas["ErrorResponse"]
        self.assertEqual(set(error["required"]), {"code", "message"})
        for key in ("code", "message"):
            self.assertEqual(error["properties"][key]["type"], "string")
        price = schemas["SizePrice"]["properties"]["price"]
        self.assertEqual(price["type"], "string")
        self.assertEqual(price["pattern"], "^[0-9]+[.][0-9]{2}$")
        self.assertEqual(schemas["BubbleTea"]["properties"]["prices"]["minItems"], 1)

    def test_legacy_missing_category_preserves_envelope(self):
        session = Mock()
        session.query.return_value.filter.return_value.first.return_value = None
        with patch.dict(app.dependency_overrides, {get_db: lambda: session}):
            response = self.client.get("/categorias/99999")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "result": None})

    def test_topping_detail(self):
        for item in app.state.catalog["toppings"]:
            response = self.client.get(f"/v1/toppings/{item['id']}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), item)

    def test_price_precision(self):
        for resource in ("milks", "toppings"):
            for item in self.client.get(f"/v1/{resource}").json():
                self.assertRegex(item["extraPrice"], r"^[0-9]+[.][0-9]{2}$")

    def test_response_validation(self):
        for price in (0.5, "0.5", "0.500", None):
            rows = [{"id": 1, "name": "Test", "extraPrice": price}]
            with self.subTest(price=price), patch.dict(app.state.catalog, toppings=rows):
                with self.assertLogs("routers.v1_catalog"):
                    response = self.client.get("/v1/toppings/1")
                message = self.assert_error(response, 500, "internalError")
                self.assertEqual(message, "An unexpected error occurred.")

    def test_order_and_nullable_field(self):
        rows = [{"id": i, "name": str(i), "nameZh": None} for i in (3, 1)]
        read_file = catalog.read_json

        def read(path):
            if path.name == "bubble-teas.json":
                return []
            return rows if path.name == "categories.json" else read_file(path)

        with patch("catalog.read_json", side_effect=read):
            data = catalog.load_catalog()
        with patch.object(app.state, "catalog", data):
            self.assertEqual(self.client.get(URL).json(), rows[::-1])
            self.assertEqual(self.client.get(URL + "/3").json(), rows[0])

    def test_detail(self):
        response = self.client.get(URL + "/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"id": 1, "name": "Té con Leche", "nameZh": "奶茶"})

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        body = response.json()
        self.assertEqual(set(body), {"code", "message"})
        self.assertEqual(body["code"], code)
        self.assertIsInstance(body["message"], str)
        self.assertTrue(body["message"])
        return body["message"]

    def test_unknown(self):
        for url in (URL, "/v1/toppings", DRINKS):
            self.assert_error(self.client.get(url + "/99999"), 404, "notFound")

    def test_invalid(self):
        for url in (URL, "/v1/toppings", DRINKS):
            for value in ("0", "-1", "abc", "1.0", "1.5", "1_0"):
                with self.subTest(url=url, value=value):
                    response = self.client.get(url + "/" + value)
                    self.assertIn("id", self.assert_error(response, 422, "invalidParameter"))

    def test_generic_failure(self):
        with patch.object(app.state, "catalog", {}), self.assertLogs("routers.v1_catalog"):
            message = self.assert_error(self.client.get(URL), 500, "internalError")
            self.assertEqual(message, "An unexpected error occurred.")

    def test_openapi(self):
        spec = self.client.get("/openapi.json").json()
        model = spec["components"]["schemas"]["Category"]
        self.assertEqual(set(model["required"]), {"id", "name", "nameZh"})
        types = model["properties"]["nameZh"]["anyOf"]
        self.assertEqual({t["type"] for t in types}, {"string", "null"})
        models = {
            "bubble-teas": "BubbleTea", "bubble-teas/{id}": "BubbleTea",
            "bubble-teas/random": "BubbleTea",
            "categories": "Category", "categories/{id}": "Category",
            "allergens": "Allergen", "sizes": "Size", "milks": "Milk",
            "toppings": "Topping", "toppings/{id}": "Topping",
        }
        self.assertEqual({p for p in spec["paths"] if p.startswith("/v1/")},
                         {"/v1/" + path for path in models})
        params = spec["paths"][DRINKS]["get"]["parameters"]
        self.assertEqual({p["name"]: p["schema"]["type"] for p in params},
                         {"category": "integer", "vegan": "boolean",
                          "hot": "boolean", "caffeine": "boolean"})
        self.assertTrue(all(not p["required"] for p in params))
        self.assertEqual(spec["paths"][DRINKS + "/random"]["get"].get("parameters", []), [])
        schemas = spec["components"]["schemas"]
        drink = schemas["BubbleTea"]
        self.assertEqual(set(drink["required"]), {
            "id", "name", "description", "imageUrl", "categoryId", "isHotAvailable",
            "isVegan", "hasCaffeine", "allergenIds", "prices",
        })
        for field in ("description", "imageUrl"):
            self.assertEqual({t["type"] for t in drink["properties"][field]["anyOf"]},
                             {"string", "null"})
        self.assertEqual(drink["properties"]["prices"]["items"]["$ref"],
                         "#/components/schemas/SizePrice")
        self.assertEqual(set(schemas["SizePrice"]["required"]), {"sizeId", "price"})
        for path, name in models.items():
            operation = spec["paths"]["/v1/" + path]["get"]
            responses = operation["responses"]
            schema = responses["200"]["content"]["application/json"]["schema"]
            errors = ["500"]
            if path.endswith("/{id}"):
                self.assertEqual(operation["parameters"][0]["schema"]["exclusiveMinimum"], 0)
                errors.extend(["404", "422"])
            elif path.endswith("/random"):
                errors.append("404")
            else:
                if path == "bubble-teas":
                    errors.append("422")
                self.assertEqual(schema["type"], "array")
                schema = schema["items"]
            self.assertEqual(schema["$ref"], f"#/components/schemas/{name}")
            for status in errors:
                error = responses[status]["content"]["application/json"]["schema"]
                self.assertEqual(error["$ref"], "#/components/schemas/ErrorResponse")
        for name in ("Milk", "Topping"):
            price = spec["components"]["schemas"][name]["properties"]["extraPrice"]
            self.assertEqual(price["type"], "string")
            self.assertEqual(price["pattern"], "^[0-9]+[.][0-9]{2}$")

    def test_legacy_registration(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        for path in ("/", "/bubbleteas/", "/bubbleteas/random", "/bubbleteas/{bubbletea_id}",
                     "/categorias/", "/categorias/{categoria_id}", "/toppings",
                     "/toppings/{topping_id}", "/alergenos"):
            self.assertIn("get", paths[path])
        for path in ("/categorias/invalid", "/toppings/invalid", "/bubbleteas/invalid"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 422)
            self.assertIn("detail", response.json())


class StartupTests(unittest.TestCase):
    def assert_startup_rejected(self, expected, **changes):
        read = catalog.read_json
        path = catalog.DATA / "bubble-teas.json"
        drink = dict(read(path)[0], id=700, **changes)

        def altered(resource):
            return [drink] if resource == path else read(resource)

        with patch("catalog.read_json", side_effect=altered):
            with self.assertRaisesRegex(RuntimeError, rf"bubble-teas\.json drink 700.*{expected}"):
                with TestClient(app):
                    self.fail("Invalid drink reached application startup")

    def test_unknown_category(self):
        self.assert_startup_rejected("unknown categoryId 99999", categoryId=99999)

    def test_unknown_allergen(self):
        self.assert_startup_rejected("unknown allergenId 99999", allergenIds=[1, 99999])

    def test_unknown_price_size(self):
        self.assert_startup_rejected(
            "unknown sizeId 99999", prices=[{"sizeId": 99999, "price": "4.50"}]
        )

    def test_duplicate_allergens(self):
        self.assert_startup_rejected("allergenIds", allergenIds=[1, 1])

    def test_duplicate_price_sizes(self):
        self.assert_startup_rejected(
            "duplicate sizeId 1",
            prices=[{"sizeId": 1, "price": "4.50"}, {"sizeId": 1, "price": "5.00"}],
        )

    def test_empty_prices(self):
        self.assert_startup_rejected("prices", prices=[])

    def test_invalid_catalog(self):
        schemas = catalog.DATA / "schemas"
        with tempfile.TemporaryDirectory() as directory, patch.object(catalog, "DATA", Path(directory)):
            path = Path(directory) / "bubble-teas.json"
            shutil.copytree(schemas, Path(directory) / "schemas")
            for content in (None, "{", "{}"):
                if content is not None:
                    path.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "bubble-teas.json"):
                    with TestClient(app):
                        self.fail("Startup should have failed")

    def test_no_database(self):
        subprocess.run(
            [sys.executable, "-B", "-c", """
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

with patch("dotenv.load_dotenv", return_value=False), patch(
    "pymysql.connections.Connection.connect", side_effect=AssertionError
) as connect:
    from main import app
    import catalog
    with patch("main.load_catalog", wraps=catalog.load_catalog) as load:
        with TestClient(app) as client:
            assert set(app.state.catalog) == set(catalog.RESOURCES)
            assert client.get("/v1/categories").status_code == 200
            assert client.get("/v1/categories/1").status_code == 200
            for path in ("bubble-teas", "bubble-teas/1", "bubble-teas/random",
                         "allergens", "sizes", "milks", "toppings", "toppings/1"):
                assert client.get("/v1/" + path).status_code == 200
        load.assert_called_once_with()
    connect.assert_not_called()
"""],
            cwd=Path(__file__).resolve().parents[1],
            env={},
            check=True,
        )
