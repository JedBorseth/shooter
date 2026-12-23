"""Check import scope with text fixtures, without running Godot."""

import tempfile
import unittest
from pathlib import Path

from build_textures import TEXTURES, fix_imports
from surface_recipes import RECIPES
from world_detail import surface_params

MATERIALS = TEXTURES.parents[1] / "materials"


class FixImportsTest(unittest.TestCase):
    def test_updates_only_managed_imports(self):
        texture = (
            "compress/mode=0\ncompress/normal_map=0\n"
            "mipmaps/generate=false\ndetect_3d/compress_to=1\n"
        )
        compressed_normal = (
            "compress/mode=2\ncompress/normal_map=1\n"
            "mipmaps/generate=true\ndetect_3d/compress_to=0\n"
        )
        prop = "meshes/light_baking=1\nmeshes/lightmap_texel_size=0.2\n"
        baked_prop = "meshes/light_baking=2\nmeshes/lightmap_texel_size=0.1\n"
        knife = "meshes/light_baking=0\n_subresources={}\n"
        fixtures = {
            "textures/brick/normal.jpg.import": (texture, compressed_normal),
            "props/fire_barrel/barrel_stove_nor_gl_1k.jpg.import": (texture, compressed_normal),
            "props/fire_barrel/fire_barrel.gltf.import": (prop, baked_prop),
            "props/fire_barrel/unregistered.gltf.import": (prop, prop),
            "textures/effects/flash.png.import": (texture, texture),
            "weapons/knife/knife.glb.import": (knife, knife),
        }
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory)
            for name, (original, _) in fixtures.items():
                path = assets / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(original)

            fix_imports(assets)

            for name, (_, expected) in fixtures.items():
                with self.subTest(name=name):
                    self.assertEqual((assets / name).read_text(), expected)


class SurfaceParamsTest(unittest.TestCase):
    def test_committed_materials_have_their_sets_parameters(self):
        """A Blender build rewrites its materials without them; run
        `build_textures.py --materials` after one."""
        paths = [p for p in MATERIALS.glob("*/*.tres") if "shaders/world" in p.read_text()]
        self.assertGreater(len(paths), 50)
        for path in paths:
            with self.subTest(material=str(path.relative_to(MATERIALS))):
                text = path.read_text()
                self.assertEqual(surface_params(text, path.parent.name, path.stem), text)

    def test_a_chipped_set_marks_the_material(self):
        text = (
            '[ext_resource path="res://shaders/world.gdshader"]\n'
            '[ext_resource path="res://assets/textures/corrugated/albedo.jpg"]\n'
            "shader_parameter/metallic_scale = 1\n"
        )
        new = surface_params(text)
        self.assertIn("shader_parameter/chips = 1\n", new)
        self.assertIn("shader_parameter/metal_base = 1\n", new)
        self.assertEqual(surface_params(new), new)

    def test_every_recipe_is_built(self):
        for name in RECIPES:
            for file in ("albedo", "normal", "orm"):
                with self.subTest(set=name, file=file):
                    self.assertTrue((TEXTURES / name / f"{file}.jpg.import").exists())
