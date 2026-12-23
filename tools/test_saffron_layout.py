"""Saffron's layout checks and the committed scene's freshness, for CI.

Runs the checks in tools/saffron_checks.py (no clear line between the spawn
yards, spawns out of the enemy's sight, no long open lines, safe spawns even
with the enemy in our half, the league limits measured between the sides, a
floor under every doorway), and checks that godot/scenes/saffron.tscn was written from the
current layout (its layout_hash metadata), city.gltf from the current layout
and models (city.hash), and the lightmap from that mesh (saffron.bake.hash,
written by tools/bake_lightmaps.sh). No dependencies:

    python -m unittest discover -s tools -p "test_saffron_layout.py" -v
"""

import re
import unittest
from pathlib import Path

import saffron_checks as checks
import saffron_layout as L

SCENE = Path(__file__).resolve().parent.parent / "godot/scenes/saffron.tscn"


class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        L.build()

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

    def test_spawn_areas_open_onto_a_way_out(self):
        checks.check_spawn_areas()

    def test_a_team_starts_in_a_line(self):
        checks.check_start_spawns()

    def test_hardpoint_rotation_moves(self):
        checks.check_hardpoint_hops()

    def test_ranked_limits(self):
        """Arrivals, rotations, sites, power positions, and spawns, measured."""
        checks.check_competitive()

    def test_flags_and_zones_are_named_once(self):
        self.assertEqual([f[1] for f in L.DOM_FLAGS], ["A", "B", "C"])
        self.assertEqual(len({z[0] for z in L.HARDPOINTS}), len(L.HARDPOINTS))

    def test_doorways_have_floors(self):
        """Nobody falls through a doorway, and every one leads somewhere."""
        self.assertGreater(checks.check_doorways(), 30)

    def test_lightmap_uvs_are_our_own(self):
        """Every lit mesh in city.gltf carries its own lightmap UVs and size,
        and the importer leaves them alone: Godot's unwrap differs between
        machines, so a bake made on one would be read wrong on another."""
        self.assertGreaterEqual(checks.check_lightmap_uvs(), 6)

    def test_flag_b_stands_in_the_open(self):
        """B stands in the courtyard: no collision at its feet."""
        _n, _l, (x, y, z), _r = L.DOM_FLAGS[1]
        self.assertTrue(checks.free((x, y + 1.0, z)))

    def test_build_is_idempotent(self):
        before = len(L.COLLIDERS)
        L.build()
        self.assertEqual(len(L.COLLIDERS), before)

    def test_scene_matches_layout(self):
        found = re.search(r'metadata/layout_hash = "([0-9a-f]+)"', SCENE.read_text())
        self.assertIsNotNone(found, "the scene has no layout_hash; run tools/build_saffron.py")
        self.assertEqual(found.group(1), checks.layout_hash(),
                         "the scene is stale: run tools/build_saffron.py and rebake")

    def test_scene_holds_the_city(self):
        """The bake saves the scene again, and once saved it without the mesh."""
        text = SCENE.read_text()
        self.assertIn("res://assets/maps/saffron/city.gltf", text)
        self.assertIn('[node name="City"', text)

    def test_mesh_matches_layout(self):
        self.assertTrue(checks.MESH_HASH.exists(), "no city.hash; run tools/build_saffron_city.py in Blender")
        self.assertEqual(checks.MESH_HASH.read_text().strip(), checks.mesh_hash(),
                         "city.gltf is stale: rebuild it in Blender (tools/build_saffron_city.py) and rebake")

    def test_lightmap_matches_mesh(self):
        self.assertTrue(checks.BAKE_HASH.exists(), "no saffron.bake.hash; run tools/bake_lightmaps.sh")
        self.assertEqual(checks.BAKE_HASH.read_text().strip(), checks.MESH_HASH.read_text().strip(),
                         "the lightmap was baked for another mesh: rebake (tools/bake_lightmaps.sh)")
        self.assertIn("light_data", SCENE.read_text(), "the scene has no lightmap: rebake")


if __name__ == "__main__":
    unittest.main()
