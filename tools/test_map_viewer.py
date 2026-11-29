import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "map_viewer"))

from request import parse_view_spec
from serve import build_views_string


class MapViewerRequestParsingTest(unittest.TestCase):
    def test_parse_view_spec_five_fields(self):
        view = parse_view_spec("start:20,0,30,0,-5")
        self.assertEqual(view["name"], "start")
        self.assertEqual(view["x"], 20)
        self.assertEqual(view["y"], 0)
        self.assertEqual(view["z"], 30)
        self.assertEqual(view["heading"], 0)
        self.assertEqual(view["pitch"], -5)
        self.assertNotIn("fov", view)

    def test_parse_view_spec_with_fov(self):
        view = parse_view_spec("top:1,2,3,90,10,70")
        self.assertEqual(view["fov"], 70)

    def test_parse_view_spec_rejects_bad(self):
        with self.assertRaises(ValueError):
            parse_view_spec("bad")
        with self.assertRaises(ValueError):
            parse_view_spec("bad:1,2,3")

    def test_build_views_string(self):
        views = [
            {"name": "start", "x": 20, "y": 0, "z": 30, "heading": 0, "pitch": -5},
            {"name": "top", "x": 1, "y": 2, "z": 3, "heading": 90, "pitch": 10, "fov": 70},
        ]
        s = build_views_string(views)
        self.assertEqual(s, "start:20,0,30,0,-5;top:1,2,3,90,10,70")

    def test_build_views_string_empty(self):
        self.assertEqual(build_views_string([]), "")
        self.assertEqual(build_views_string(None), "")


if __name__ == "__main__":
    unittest.main()
