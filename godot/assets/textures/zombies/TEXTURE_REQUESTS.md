# Warehouse Zombies — Apocalyptic Fire & Burned Look Texture Requests

Textures needed to replace or upgrade the recoloured/composited placeholder decals and surface masks used by Warehouse's apocalyptic fire pass. Generate each image with OpenAI `gpt-image` via ChatGPT (matching `PROMPTS.md` in this directory) and save to the path listed in each section.

Existing decals wired with `scripts/zombies_art_decal.gd` (`blood_handprints_decal_1..2`, `claw_marks_decal_1..2`, `scorch_decal_1..2`, `soot_plume_wall_decal_1`, `graffiti_warning_1..3`, `blood_pool_decal_1`) are already placed in `godot/scenes/warehouse.tscn` via `tools/warehouse_zombies_layout.py` and will appear automatically as soon as their `.png` files land and are imported.

Visual reference: Treyarch's Black Ops I–III Zombies (Kino der Toten, Nacht der Untoten, TranZit) finished with Modern Warfare (2019+) photoreal surface wear. All text and art are original to Warehouse; never include Call of Duty names, logos, or quotes.

---

## `godot/assets/textures/zombies/scorch_decal_1.png`

**Use** Floor and concrete wall blast/fire scorch mark beneath burning barrels, burning debris piles, and the burnt sedan.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha around outer soot edge, sRGB, generate matching normal/roughness or use flat matte soot.

```text
Top-down orthographic photoreal game decal texture of a charred black-and-ash fire scorch mark on transparent background. Deep blackened carbonized center fading outward into radial soot streaks, grey-white wood ash flecks, and faint reddish-brown heat-baked concrete discoloration at the irregular feathering rim. Completely matte dry soot surface, no flames, no glowing embers, no concrete slab background, no drop shadow, generous genuine transparent alpha around all edges. Gritty abandoned industrial warehouse apocalypse style.
```

## `godot/assets/textures/zombies/scorch_decal_2.png`

**Use** Irregular elongated scorch & burn scar under fallen roof beams and vehicle fires.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha around edges.

```text
Top-down orthographic photoreal game decal texture of an elongated charred burn scar and ash drift on genuine transparent alpha. Dark blistered soot core with patchy pale grey ash smears and scattered tiny black charcoal crumbs tapering softly to transparent edges. Matte dry finish, neutral flat lighting with no directional shadows, no flames, no floor texture behind it. Realistic industrial fire damage decal.
```

## `godot/assets/textures/zombies/soot_plume_wall_decal_1.png`

**Use** Rising vertical soot and smoke stain climbing tilt-up concrete walls and steel columns above fires and around the roof breach.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha, denser at bottom-center, fanning and feathering upward.

```text
Front-on orthographic photoreal game wall decal texture of a rising black fire soot plume stain on genuine transparent alpha. Dense oily carbon black at the bottom center, billowing and fanning upward into feathery dark grey and brownish-black smoke streaks and vertical greasy condensate trails. Matte soot, no wall concrete visible behind it, flat neutral lighting, generous genuine transparent alpha around top, left, and right edges. Realistic warehouse fire damage.
```

## `godot/assets/textures/zombies/burned_concrete_albedo.png`

**Use** Seamless tileable charred/heat-spalled concrete surface for burned slabs, wall patches, and rubble props.
**Post-processing** 1024×1024 seamless tileable RGB PNG (derive `_normal.png` with `tools/derive_normals.py`).

```text
Seamless tileable top-down PBR albedo texture of heavily fire-damaged, soot-blackened industrial warehouse concrete. Heat-cracked grey concrete heavily darkened by smoke staining, patchy black char deposits, pale grey ash settled into fine fractures, and minor heat-spalled aggregate pits. Even flat diffuse lighting with zero directional shadows or highlights, high micro-detail, photoreal Modern Warfare material quality, strictly seamless on all four edges.
```

## `godot/assets/textures/zombies/charred_wood_albedo.png`

**Use** Seamless tileable charred alligator-skin wood texture for burnt pallets, crates, collapsed roof timbers, and scorched barricade boards.
**Post-processing** 1024×1024 seamless tileable RGB PNG (derive `_normal.png` with `tools/derive_normals.py`).

```text
Seamless tileable flat PBR albedo texture of deeply charred burned timber planks. Matte black carbonized alligator-scale cracking across rough pine wood grain, subtle dark umber scorched wood peeking through deeper splits, and fine pale grey wood ash dusted into the crevices. Even diffuse lighting, no glowing embers, no directional shadows, photoreal game material, strictly seamless on all four edges.
```

## `godot/assets/textures/zombies/ash_ground_albedo.png`

**Use** Seamless tileable ash-and-cinder ground texture for ash piles and exterior Field scorched patches.
**Post-processing** 1024×1024 seamless tileable RGB PNG (derive `_normal.png` with `tools/derive_normals.py`).

```text
Seamless tileable top-down PBR albedo texture of apocalyptic ground covered in thick grey-black volcanic-like fire ash, crushed black charcoal splinters, burnt paper scraps, and dark charred soil. Matte dusty surface, low contrast so characters read clearly over it, flat neutral lighting with no shadows or glowing coals, photoreal material scan look, strictly seamless on all four edges.
```

## `godot/assets/textures/zombies/blood_handprints_decal_1.png`

**Use** Desperate bloody handprints smeared and sliding down concrete walls beside the boarded windows and locked shutters.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game wall decal on genuine transparent alpha: three frantic dried dark crimson bloody human handprints sliding downward with finger drag streaks and small coagulated drips. Deep oxidized dried-blood oxblood and dark brown-red tones, slight wet sheen in thick patches, rough gritty palm texture. No wall background, no drop shadow, generous genuine transparent alpha around all edges. Black Ops Zombies horror aesthetic.
```

## `godot/assets/textures/zombies/blood_handprints_decal_2.png`

**Use** Secondary handprint smear cluster for doorframes, office glass partitions, and crates.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game wall decal on genuine transparent alpha: a desperate smeared bloody handprint pressed and dragged sideways with four streaked fingertip trails and tiny dark red spatter droplets. Deep dark dried oxblood crimson with brownish dried edges. No wall background, no shadows, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/claw_marks_decal_1.png`

**Use** Deep bloody scratch and claw gouges on walls and frames around all 9 zombie entry windows.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game decal on genuine transparent alpha: four jagged parallel claw scratch gouges raked diagonally downward through grime, smeared with dark dried crimson blood and chipped grey concrete dust along the torn edges. Gritty realistic industrial horror detail, flat lighting, no wall background, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/claw_marks_decal_2.png`

**Use** Heavy frantic scratch cluster on wooden frames, doors, and shutter jambs.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game decal on genuine transparent alpha: frantic overlapping vertical scratch marks and broken fingernail claw scrapes stained with dark oxidized dried blood and soot. Compact cluster suitable for a door jamb or window sill. No background surface, no shadow, genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/blood_pool_decal_1.png`

**Use** Thick dark blood pools beneath covered bodies, broken barriers, and fallen equipment.
**Post-processing** 1024×1024 RGBA PNG, genuine transparent alpha.

```text
Top-down orthographic photoreal horror game floor decal on genuine transparent alpha: an irregular pooled puddle of dark coagulated blood with small satellite splash droplets and a short drag tail along one edge. Very dark oxblood crimson center transitioning to dried rust-brown crusts at the irregular rim. Flat diffuse lighting without specular white glares baked in, no floor behind it, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/graffiti_warning_1.png`

**Use** Scrawled warning in Shift Office (start room) facing the player on spawn. Original text only.
**Post-processing** 1024×512 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game wall decal on genuine transparent alpha: frantic hand-scrawled warning text reading "THEY COME AT NIGHT" painted roughly in dripping dark dried blood-red and smeared charcoal soot. Uneven panicked all-caps brushstrokes with paint drips and dry-brush scratches. Original industrial horror survivor graffiti, no background wall, no icons or logos, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/graffiti_warning_2.png`

**Use** Scrawled warning beside the locked shutter / debris doors leading out of Shift Office and Production. Original text only.
**Post-processing** 1024×512 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game wall decal on genuine transparent alpha: frantic hand-scrawled warning text reading "DO NOT OPEN" with a rough jagged underline, smeared in dripping dark oxblood red paint and grime. Uneven desperate brush/finger strokes, drips running down from the letters. No wall background, no logos, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/graffiti_warning_3.png`

**Use** Scrawled warning near the Field / Power Switch and Docks. Original text only.
**Post-processing** 1024×512 RGBA PNG, genuine transparent alpha.

```text
Front-on orthographic photoreal horror game wall decal on genuine transparent alpha: frantic hand-scrawled survivor graffiti reading "NO WAY OUT" in faded flaking off-white chalky spray paint over smeared dark soot and a faint dried blood hand swipe at the corner. Rough panicked uneven all-caps letters, dripping edges. No wall background, no logos, generous genuine transparent alpha around all edges.
```

## `godot/assets/textures/zombies/flame_apocalypse_8x4.png`

**Use** Optional upgrade to the existing `assets/textures/effects/flame_8x4.png` flipbook for larger roaring oil-drum and vehicle fires (32 frames arranged 8 columns × 4 rows).
**Post-processing** 2048×1024 RGBA PNG (8×4 regular grid of 256×256 cells, black/transparent background, seamless looping sequence).

```text
8x4 sprite sheet flipbook grid (8 columns across, 4 rows down, 32 evenly spaced frames) of a single roaring turbulent oil-fire flame tongue rising from the bottom center of each cell on a pure black background. High-contrast incandescent yellow-white core, vivid deep orange-red licking tendrils, dark smoky orange outer tips, crisp photographic fire detail without text, grid lines, borders, or cropping against cell edges. Seamless looping fire animation sequence for a modern AAA shooter VFX shader.
```
