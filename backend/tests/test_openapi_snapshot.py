import json
import unittest

from generate_openapi_snapshot import SNAPSHOT, build_snapshot


class OpenAPISnapshotTests(unittest.TestCase):
    def test_v1_contract(self):
        regenerate = "From backend/, run python -B generate_openapi_snapshot.py"
        try:
            expected = json.loads(SNAPSHOT.read_bytes())
        except (OSError, ValueError) as exc:
            self.fail(f"Cannot read the v1 snapshot ({exc}). {regenerate}")
        self.assertEqual(build_snapshot(), expected, f"Review the v1 contract change. {regenerate}")
