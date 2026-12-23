"""Breakwater's layout checks and the committed scene's freshness, for CI.

Runs the checks in tools/breakwater_checks.py (no clear line between the
spawn yards, spawns out of the enemy's sight, no long open lines, safe spawns
even with the enemy in our half, both sides as far from every objective), and
checks that godot/scenes/breakwater.tscn was written from the
current layout (its layout_hash metadata), city.gltf from the current layout
and models (city.hash), the rain's cover map from that mesh and the props
(rain_map.tres, tools/bake_rain_cover.py), and the lightmap from that mesh
(breakwater.bake.hash, written by tools/bake_lightmaps.sh). No dependencies:

    python -m unittest discover -s tools -p "test_breakwater_layout.py" -v
"""

import math
import re
import unittest
from pathlib import Path

import bake_rain_cover as rain
import breakwater_checks as checks
import breakwater_layout as L

SCENE = Path(__file__).resolve().parent.parent / "godot/scenes/breakwater.tscn"


class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        L.build()

    def test_the_sides_are_different_places(self):
        """Turned half round, the map must not look like itself: the owner
        asked for two sides that differ, balanced by timing alone."""
        solid = [(x, z) for x in range(-40, 41, 2) for z in range(-36, 37, 2) if not checks.free((x + 0.5, 1.0, z + 0.5))]
        twins = sum(not checks.free((-x - 0.5, 1.0, -z - 0.5)) for x, z in solid)
        self.assertLess(twins / len(solid), 0.6)

    def test_spawn_yards_are_closed_to_each_other(self):
        self.assertGreater(checks.check_yards_closed(), 1000)

    def test_spawns_out_of_enemy_sight(self):
        checks.check_spawn_sightlines()

    def test_no_long_open_lines(self):
        checks.check_long_sightlines()
        checks.check_perch_duels()

    def test_safe_spawns_remain(self):
        self.assertGreaterEqual(checks.check_home_perches(), 15)
        self.assertGreaterEqual(checks.check_incursions(), 8)

    def test_a_push_leaves_two_areas(self):
        checks.check_one_push_flips_one_area()

    def test_spawn_areas_open_onto_a_way_out(self):
        checks.check_spawn_areas()

    def test_a_team_starts_in_a_line(self):
        checks.check_start_spawns()

    def test_hardpoint_rotation_moves(self):
        checks.check_hardpoint_hops()

    def test_ranked_limits(self):
        """Arrivals, rotations, sites, power positions, and spawns, measured."""
        checks.check_competitive()

    def test_domination_flags_are_balanced(self):
        """A and C lie as far from their teams' starts as each other, on
        their own sides, and B between them."""
        flags = {label: (x, y, z, r) for _n, label, (x, y, z), r in L.DOM_FLAGS}
        self.assertEqual(sorted(flags), ["A", "B", "C"])
        self.assertLess(flags["A"][0], -20.0)
        self.assertGreater(flags["C"][0], 20.0)
        self.assertLess(abs(flags["B"][0]), 3.0)
        self.assertLess(abs(flags["B"][2]), 8.0)
        self.assertEqual({r for *_at, r in flags.values()}, {3.0})
        starts = {team: L.spawn_points(team)[0] for team in (0, 1)}
        ways = [math.dist(starts[team], flags[label][:3]) for team, label in ((0, "A"), (1, "C"))]
        self.assertLess(abs(ways[0] - ways[1]), 3.0)

    def test_flag_b_stands_in_the_open(self):
        """B sits on the hard among the containers: no collision at its feet."""
        _n, _l, (x, y, z), _r = L.DOM_FLAGS[1]
        self.assertTrue(checks.free((x, y + 1.0, z)))

    def test_build_is_idempotent(self):
        before = len(L.COLLIDERS)
        L.build()
        self.assertEqual(len(L.COLLIDERS), before)

    def test_scene_matches_layout(self):
        found = re.search(r'metadata/layout_hash = "([0-9a-f]+)"', SCENE.read_text())
        self.assertIsNotNone(found, "the scene has no layout_hash; run tools/build_breakwater.py")
        self.assertEqual(found.group(1), checks.layout_hash(),
                         "the scene is stale: run tools/build_breakwater.py and rebake")

    def test_mesh_matches_layout(self):
        self.assertTrue(checks.MESH_HASH.exists(), "no city.hash; run tools/build_breakwater_city.py in Blender")
        self.assertEqual(checks.MESH_HASH.read_text().strip(), checks.mesh_hash(),
                         "city.gltf is stale: rebuild it in Blender (tools/build_breakwater_city.py) and rebake")

    def test_rain_cover_matches_mesh(self):
        """What the rain finds under a roof, baked from the same mesh and props."""
        self.assertEqual(rain.baked_hash(), rain.source_hash(),
                         "the rain's cover map is stale: run tools/bake_rain_cover.py")

    def test_lightmap_matches_mesh(self):
        self.assertTrue(checks.BAKE_HASH.exists(), "no breakwater.bake.hash; run tools/bake_lightmaps.sh")
        self.assertEqual(checks.BAKE_HASH.read_text().strip(), checks.MESH_HASH.read_text().strip(),
                         "the lightmap was baked for another mesh: rebake (tools/bake_lightmaps.sh)")
        self.assertIn("light_data", SCENE.read_text(), "the scene has no lightmap: rebake")


if __name__ == "__main__":
    unittest.main()
