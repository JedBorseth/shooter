# Work in progress: guns and soldiers (delete this file before landing)

Paused on 2026-12-21. Everything here is modelled, baked and committed; what is
left is checking and small fixes. The gloves, sleeves, PDW-9, CQ-10, M1911 and
the sky-hue shader change are on `t3/first-person-gloves`, which this branch
sits on.

| Item | State | Left |
| --- | --- | --- |
| M4A1 (`tools/weapon_m4.py`) | Seen in game, all spots | Fit the fingers: `hand_poses_test` has the right index 5.8 mm, right thumb 6.2 mm and left middle finger 2.9 mm into it |
| AK-47 (`tools/weapon_ak.py`) | An earlier build seen in the sun; `support_sections_test` passes | Fit the fingers (right middle 7.2, ring 7.1, little 3.8 mm); see the thicker front post and new guard windows in game |
| KR-12 (`tools/weapon_ak.py`) | Never seen in game | Rebuild: the guard was 2.2 mm off the stored support section (limit 2), and is widened in the source only (0.0222 to 0.0230). Then fit the fingers |
| BP-9 (`tools/weapon_bp9.py`) | First build seen in game; its end cap read as an open pipe and was remodelled | See the new cap; fit the fingers (right ring 2.3, thumb 1.3 mm) |
| M40 | First build seen in game; the scope's turrets were then re-milled | See the turrets |
| LSW-6 | The AK-47's old maps are now its own files, no visual change | Nothing |
| Soldiers (`worn_legs`, `worn_sleeves` in `tools/blender_wardrobe.py`; `tuck_boundary` in `tools/blender_hilo.py`) | Seen from the front at 5 to 30 m | Check that the torn patch at the back of the collar is gone; run `character_models_test` and `hitbox_fit_test` on the new mesh |

Never re-run `bake_support_sections.gd`: it writes the server's arm hit zones.
`bake_hand_poses.gd` writes only `hands`, the drawn finger poses.

Resume, from the repository root:

```sh
# After t3/first-person-gloves is merged:
git fetch origin && git rebase --onto origin/main 1ba31fde5369efa190b5f4e17f16297eabfe227f t3/blender-weapon-arm-soldier-models
(cd rust && cargo build)
# The KR-12, then the finish micro-detail and the imports:
blender -b --python tools/build_weapons.py -- kr12
blender -b --python tools/weapon_detail.py && python3 tools/weapon_detail.py --stamp
godot --headless --path godot --import
uv run tools/build_textures.py --fix-imports && godot --headless --path godot --import
# Finger poses, then rebuild, because the game reads the weapon files at build time:
godot --headless --path godot --script res://tests/bake_hand_poses.gd
(cd rust && cargo build)
git diff godot/data   # only `hands` may change, and only for m4, ak47, kr12, bp9
.github/scripts/godot-tests.sh weapon_models_test support_sections_test hand_poses_test \
  hitbox_fit_test character_models_test fp_throw_arm_test acog_sight_test red_dot_sight_test
# HUD silhouettes of the new models (needs a display):
godot --path godot --resolution 1600x900 --script res://tools/weapon_icons.gd
# Cost, with the GTX 1060's lock held:
tools/steady.sh tools/benchmark.sh --out after.json --compare docs/perf/baseline.json
```

Rebuild a gun with `tools/build_weapons.py -- <m4|ak47|kr12|bp9|m40>`, and the
soldier with `uv run tools/build_character_assets.py --kits soldier --no-animations`.
