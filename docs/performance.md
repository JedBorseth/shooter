# Performance

The game must stay easy to run. Every change to how it looks is measured before it merges, and the numbers go in the pull request.

## Budget

The reference card is a GTX 1060 3GB at 1920×1080. The budget is GPU time per frame at the worst benchmark viewpoint of any map (`docs/perf/budgets.json`):

| Preset | GPU budget | Leaves room for |
| --- | --- | --- |
| Low | 4 ms | weaker cards and laptops at 60 fps |
| Medium (the default) | 6.5 ms | 144 fps on the reference card with room for the CPU, 60 fps on much weaker cards |
| High | 12 ms | 60 fps |

A map over its budget while its fix waits for a decision has its own limit under `maps` in `budgets.json`, with the reason:

| Map | Preset | Limit | Why |
| --- | --- | ---: | --- |
| Breakwater | Medium | 6.9 ms | Medium's own full-screen passes. The limit was set for the map before the December 2026 rewrite; the rewritten map has not been measured on the reference card and probably misses it (below) |

### Current numbers

From `docs/perf/baseline.json`: GPU milliseconds averaged over each map's viewpoints, with the worst view in brackets. Each view is the better of two steady runs (`tools/steady.sh`, below), on the reference card.

| Map | Card | Low | Medium | High |
| --- | --- | ---: | ---: | ---: |
| Testing Area | GTX 1060 | 2.71 (2.83) | 5.24 (5.27) | 8.57 (9.02) |

The Medium column is newer than the other two, and the card has read higher since: on the evening of 2026-12-21, after the machine was restarted, the commit the Low and High columns come from measured 6.20 ms at the Testing Area's worst Medium view against the 5.83 recorded for it that afternoon, so today's Low and High read 0.3 to 1 ms above this table (Breakwater's worst view 4.05 to 4.07 on Low and 10.9 to 11.3 on High) without a change to the game. Compare a branch with `main` measured the same day, not with this table alone.

**The rewritten Breakwater** (2026-12-22) has no row yet, because no reference card was at hand, and the old map's rows went with the old map: its viewpoints are gone, so nothing could be compared with them. Both maps were measured on a GTX 1660 Ti instead, at 1440×849 (the largest window that desktop allows), worst view in brackets:

| Map | Low | Medium | High |
| --- | ---: | ---: | ---: |
| Breakwater before the rewrite | 2.18 (2.23) | 2.42 (2.53) | 4.08 (4.26) |
| Breakwater now, in the rain | 2.40 (2.74) | 3.02 (3.19) | 5.29 (5.60) |

So Medium's worst view costs about a quarter more than it did. Scaled to the old map's numbers on the GTX 1060 (3.42, 6.61, and 10.24) that is an estimate of 4.2 ms on Low, 8.3 on Medium, and 13.5 on High, over all three budgets: about 120 fps on Medium and 74 on High. Measure it on the reference card, record the baseline, and settle the limit then. On Medium the sun's shadows cost about 0.5 ms, the dressing 0.45, glow 0.35, SMAA 0.3, the rain 0.25, and the second layer of the blended surfaces 0.2. What already came off: small props cast no sun shadow and hide sooner (`SHADOWLESS`, `SMALL_PROP` in `scripts/breakwater.gd`), the sun has one shadow split over 60 m, and only High reads the second layer's roughness map. The map holds about 2.0 GB of video memory, against 1.1 GB before, most of it in its own textures at 2K.

**Saffron** (2026-12-23) has no row either, for the same reason. Beside Breakwater on an Apple M2 Pro at 1920×1080 drawn at twice the resolution, each map's six viewpoints, the median of three alternating runs, it costs less on every preset. Frame time in milliseconds, average over the views, with the average of the views' 99th-percentile frames in brackets:

| Map | Low | Medium | High | Video memory (Low, Medium, High) |
| --- | ---: | ---: | ---: | ---: |
| Saffron | 13.3 (15.1) | 16.7 (18.1) | 26.9 (29.2) | 1376, 1677, 1749 MB |
| Breakwater | 13.6 (14.8) | 18.0 (19.4) | 29.1 (31.7) | 2119, 2405, 2478 MB |

It draws about 530 calls against 709, and 3.2 million triangles against 1.2.

On the map before it, Medium's own full-screen passes were most of the frame on the reference card: glow 0.76 ms, SMAA 0.78 (FXAA would save 0.40), and fog 0.22.

Medium has no ambient occlusion. It cost 0.9 to 1.4 ms, nearly all of it the normal and roughness prepass it makes every opaque surface render (its cheapest quality saves nothing), for a slightly darker line in corners that the baked lightmap and the contact shadows already darken. In captures of Breakwater's viewpoints with and without it, the difference is hard to find. FXAA would have brought the map under 6.5 ms as well, but it leaves broken, dotted edges on railings and on the thin gaps between distant blocks, which crawl as the player moves, so SMAA stays. So does glow, which carries the muzzle flashes, lamps, and sun. Turning the depth prepass off, which nothing else on Medium needs, makes it 3 to 4 ms slower.

Occlusion culling is off on every preset. Testing every mesh against the occluders each frame cost the main thread 0.3 to 1.4 ms and hid 20 to 70 draw calls, worth 0.06 to 0.19 ms of GPU time: the map is one open yard, and its meshes are large. The occluders stay in `breakwater.tscn` (and in the tool that builds it), so `rendering/occlusion_culling/use_occlusion_culling` in the project settings turns it back on for a map with more to hide. Turning it off did not cause long frames: over eight alternating two-minute Hardpoint matches each way (2026-12-22, a shared and busy machine), the median was 12 processor hitches a minute with it off and 20 with it on (105 and 121 by wall time), and the longest draw took 11 to 16 ms either way. The spread between runs (4 to 68) followed the machine's other load, not the setting.

### Rules for a pull request that changes visuals

1. Run the benchmark on `main` and on the branch, and paste the comparison table into the PR.
2. Stay inside the budget on every preset.
3. Anything more than 5% slower on a preset needs a reason in the PR (what it buys), and the visual win has to be worth it. Prefer paying for it elsewhere: bake what can be baked, and turn the effect down on Low.
4. A PR that changes the look on purpose updates `docs/perf/baseline.json` with its own run, so the next PR compares against it.

## Rules of thumb

Measured on the reference card with the tools below. "The city map" is Slamcity, a map since cut, where many of these were measured.

**The renderer**

- Cost is per pixel, not per triangle. Draw calls and triangle counts at this scale barely move GPU time; full-screen effects do.
- A full-screen pass is never free. On Medium on the city map: sun shadows about 1.2 ms, glow 1.1, SSAO 0.9, SMAA 0.7 (FXAA 0.3), fog 0.1 to 0.3. A canvas pass over the whole screen costs about 0.13 ms when it only blends and about 0.5 ms when it reads the screen (a copy, then five samples a pixel). That is why the lens sharpens on High only.
- Temporal antialiasing costs about what 2× MSAA plus SMAA costs at 1080p: 0.6 ms less in the Testing Area, the same on the city map. On top of them it costs about 1.9 ms. High uses it alone.
- Bicubic upscaling of the glow costs about 0.35 ms and shows only on strong, wide glows, so Low and Medium upscale it bilinearly.
- A negative mipmap bias sharpens distant textures for almost nothing, as long as anisotropic filtering is on.
- Lights and luminance passes cost every pixel. A shadowless second directional light that lit only the first-person weapon (by cull mask) cost 0.16 to 0.28 ms on Medium, because every lit pixel of the world loops over it; the first-person key light lives in the viewmodel shader instead. The renderer's auto-exposure cost 0.24 to 0.35 ms on Medium; eye adaptation is estimated with rays on the CPU instead.
- The colour grade is free: a look-up table sampled inside the tonemap pass the renderer already runs. So is the colour draining at low health (the same pass's saturation).
- A short SSAO radius (0.5 m) with a strong detail pass costs the same as a wide one and gives a crisp contact line where walls, blocks, and boots meet the ground.

**Lighting**

- Bake lighting instead of computing it live. Every benchmarked map has a LightmapGI (`tools/bake_lightmaps.sh`; see [art-direction.md](art-direction.md)); No SDFGI, VoxelGI, SSIL, or screen-space reflections below High; volumetric fog is High only.
- Live lights are the most expensive thing a map can do. Lit live, the hall of Warehouse (a map since cut) cost on Medium: 122 spot lights 13.7 ms (3.7 of it their shadows), SDFGI 5.1, multimeshes 2.9, SSIL 2.6, SSR 1.9, sun shadows 1.7, reflection probes 1.4; baked, its worst Medium view was about 4 ms. Live extras whose light is also baked (reflection probes, a sun shaft through a hole in a roof) go in the `graphics_high_only` group and show on High only.
- Reflection probes are expensive here: four small interior probes on the city map cost about 0.8 ms whenever a room filled the screen, and one probe over the whole block 0.7 ms everywhere. Lightmaps light interiors instead.

**Shaders**

- Code compiled into a shader costs even when a uniform skips it: a branch on a uniform keeps the registers of the code inside it, so every pixel runs slower. Code for High in the world shader, switched off by a uniform, made Medium 0.07 ms slower, and so did wet surfaces on dry maps. Compile such paths out instead: `GraphicsQuality` rewrites `#define` lines per preset (`WORLD_DETAIL`, `SOFT_SMOKE`) and per map (`WORLD_WET`), the skyline's windows live in their own variant (`world_windows.gdshader`), and the lens swaps to its `_sun` shaders only while it has a flare to draw (their code costs about 0.08 ms on Medium even with no flare). The world shader's stripes, checkerboards, road dust, and projection in a model's own space live in `world_extras.gdshader` (`WORLD_EXTRAS`), used only by the materials that set them (vehicle paint, striped asphalt, the map models of `tools/build_models.py`): compiled into every world material they cost Breakwater's worst Medium view 0.3 ms.
- Fake detail in the shader is cheap where it covers little of the screen: the skyline's windows and the rooms behind them (interior mapping, about 40 ALU operations and no texture reads) cost about 0.2 ms on Medium on the city map.
- One texture fetch beats a few octaves of hashed noise. Sample each surface once (one projection), not three times.
- Pack masks that go together into one image. The world noise holds the brightness in R and the anti-tiling patches in G, and a chipped set's ORM holds its chips in B, so neither costs a read. On an M2 Pro at a 4K render (a 1080p window at twice the scale, wall-clock frame time, because Metal reports no GPU timestamps here) the read saved on tiled ground was too small to measure.
- A texture's size costs memory, not frame time. Taking nine world sets from 1K to 2K (2026-12-22) added 75 MB of video memory and moved Breakwater's frame time by less than the run-to-run noise (-0.7% to +1.7% by preset, on the same M2 Pro).
- Sample with the hardware's own gradients. Explicit-gradient samples (`textureGrad`) with anisotropic filtering made the world shader 0.4 ms slower on Medium, and three extra samples behind a per-pixel branch cost ten times one plain colour sample (0.7 ms against 0.06 on High on the city map).
- Two things turn on work for the whole frame, not just the pixels they cover: the first Decal on a map with no other decals (0.14 ms on Medium in the Testing Area), and a material that reads the depth buffer (`hint_depth_texture`), which makes the renderer copy it (about 0.1 ms). Contact shadows avoid both: each is a flat quad laid on the ground by a ray. Gun smoke's soft edge reads depth on High only, where the firefight already copies it.

**Geometry and textures**

- Fine vertex grids are not free: shading the Testing Area's floor in 1 m cells and its walls in 25 cm columns cost 0.3 to 0.6 ms, from distant triangles turned to slivers. Keep surfaces one quad each and lay stains and streaks over them as small strips in the same material.
- Decals cost per pixel they cover and per lighting cluster they touch: keep them few and small, and keep ground decals shallow (the city map projected them at most 0.4 m deep). Paint long road markings as thin geometry: the city map's markings as decals cost about 0.15 ms more on Medium than as strips in its city mesh.
- Dense models far away cost more than their triangle count suggests: triangles smaller than a pixel shade a block of pixels each. Breakwater builds what stands beyond the boundary coarser (`FarModel` in `tools/build_breakwater_city.py`: half the sides on round parts, one subdivision level, no nuts or small text). On the map before this one that took 300k triangles and about 0.1 ms off Medium with no visible change. Raised lettering is the other surprise: a bevelled letter was about 163 triangles, a quarter of the harbour's first build, so text up to 12 mm thick is flat (`PAINTED` in `tools/build_slamcity_city.py`).
- A generated map's mesh (Breakwater's, as the city map's) is merged per chunk and material (about 50 materials on the city map), and each chunk casts its shadows through one merged shadow-only twin. Small things sit in a grid of `_detail` chunks that cast no shadow and hide beyond 45 m; they take one light sample for the whole chunk, so what lies on a big shaded surface (rust runs on a hull) belongs in the main mesh, or it glows. A visibility range only works when a mesh's origin is near its geometry. Map models built by `tools/build_models.py` have the same shadow twins (`scripts/map_render.gd`), and their `_detail` meshes are hidden on Low.
- Textures are compressed on the GPU (BPTC/S3TC) with mipmaps: 1K for most surfaces, 2K only for the weapon in view.

**Characters**

- Characters cost through their triangles at range more than through skinning or shading. Freezing every character's animation saved nothing measurable on the city map, a plain material 0.03 ms, and drawing them at their coarsest LOD 0.06 ms. Keep each character to one surface, and give it a decimated far mesh: `SoldierRig` draws `BodyFar` (about a fifth of the triangles) in place of `Body` past 15 m, because Godot's automatic LODs simplify a kit of many small parts poorly. Other players' weapons drop to coarser LODs sooner (`WORLD_LOD_BIAS`, 0.35).

**Effects**

- Combat effects come from fixed pools in `CombatEffects` (`rust/game/src/effects.rs`, `BUDGETS`), and an impact hides once its particles are done, so an idle pool draws nothing:

  | Pool | Low | Medium | High |
  | --- | ---: | ---: | ---: |
  | Impacts playing | 12 | 20 | 32 |
  | Bullet holes kept | 16 | 48 | 96 |
  | Blood spatters kept | 4 | 12 | 24 |
  | Tracers in flight | 8 | 16 | 24 |
  | Scorch marks kept | 4 | 8 | 12 |
  | Fires burning | 2 | 4 | 6 |
  | Fired cases | 12 | 24 | 40 |

- Big transparent puffs are the expensive part of a fight. The blood mist is three lit quads per hit; at five it cost about 0.25 ms on Medium in the firefight.
- Transparent particles cost a lot up close: one steam vent filling the view cost 0.15 to 0.5 ms on Medium. Use few, small particles, and no proximity fade. A map's smoke plumes, steam, and spray mist are in the `graphics_ambient_puffs` group, and Low emits half of them, as Call of Duty's low particle quality does (the city map's plume cost 0.32 ms of Low's 4 ms).
- Big lit smoke costs through its lighting. Lit per pixel, the city map's plume (44 puffs of 9 to 13 m) cost 0.8 ms at the worst view. A camera-facing puff has one normal across the quad, so `smoke.gdshader` lights per vertex without shadow lookups: 0.34 ms less, with no visible change.
- Smoke grenade clouds are not in the budget table: they block sight, so every preset draws every cloud (`protocol::MAX_SMOKES`). What one, two and three clouds add on the GTX 1060 at 1080p, at a steady clock (2026-12-22; in brackets, the flipbook billows they replaced):

  | Preset | 6 m from the first | Inside the first |
  | --- | --- | --- |
  | Low | 0.6, 0.9, 1.1 ms (1.1, 1.6, 1.7) | -0.7, 0.3, 1.1 ms (0.6, 1.4, 3.4) |
  | Medium | 0.8, 1.4, 1.7 ms (1.7, 2.5, 2.8) | -1.2, 0.4, 1.8 ms (1.0, 2.2, 5.7) |
  | High | 0.8, 1.5, 1.7 ms (1.8, 2.7, 3.2) | -1.1, 0.8, 2.4 ms (1.4, 2.5, 7.0) |

  A cloud is one sphere drawn twice: a pass that writes depth where the smoke blocks sight (0.1 to 0.3 ms with clouds ahead), then the smoke, a short march through a volume. Nothing behind the first is shaded, so a cloud round the camera makes the frame cheaper. Its light is worked out once, when it pops: lit by the engine for every pixel, a cloud round the camera cost 2 ms more.
- A heat haze over hot barrels needs a copy of the screen and cost 0.4 ms on High in the firefight; it is left out.

## Run the benchmark

Build the extension, then from the repo root:

```sh
tools/benchmark.sh --out after.json                                   # every map and preset
tools/benchmark.sh --out after.json --compare docs/perf/baseline.json # and compare
just bench                                                            # the same comparison
```

`tools/benchmark.sh` runs `godot/tests/benchmark.gd` at 1920×1080 (under `xvfb-run` when there is no display). It loads the Testing Area, Breakwater, and Saffron. It visits every map once first, so shader compiles do not land in the first number, then holds each fixed viewpoint for 30 warm-up frames and 120 measured frames at each preset. It prints frame time, 99th-percentile frame time, GPU time, and draw calls (and how many went into shadow maps), and writes CPU render time, primitives, and video memory to the JSON. The sentry is switched off, so nothing fires.

`tools/bench_compare.py before.json after.json` prints a Markdown table of the two runs to paste into the PR, and exits non-zero if a map and preset got more than 5% slower in GPU or frame time (`--max-regression`), so a loop can stop on a regression. Comparisons use only rows measured on the same card: a row with an `adapter` overrides the file's default.

| Variable | Effect |
| --- | --- |
| `BENCH_MAPS` | comma list of `testing`, `breakwater`, `saffron` (default all) |
| `BENCH_PRESETS` | comma list of `low`, `medium`, `high` (default all) |
| `BENCH_FRAMES` | frames measured per viewpoint (default 120, at least 10) |
| `BENCH_CAPTURE` | a directory for a screenshot of every viewpoint, for before-and-after comparisons |
| `BENCH_MOTION_BLUR` | `1` to measure with motion blur on |
| `BENCH_OUT` | the JSON file (`--out` sets it) |

The viewpoints are in `MAPS` in `benchmark.gd`. Change them only together with the baseline, or the comparison stops being fair.

### Measure steadily

GPU time comes from the renderer's own timestamps, so it scales with the card's clock, and the driver drops the clock whenever the card idles between frames: on Low, and whenever other programs slow the frame rate. Within one run on the reference card the clock wandered from 999 to 1923 MHz. `tools/steady.sh <command>` fixes both causes. It starts a headless X server on the NVIDIA driver, sets the driver's "prefer maximum performance" mode through it (GeForce cards of this age cannot lock their clock with `nvidia-smi -lgc`), and runs the command on that display at a raised CPU priority, in a systemd slice of its own (a priority only ranks processes inside one slice, so on a busy machine the command would otherwise share its login's part of the CPU). Frames are then presented on the GPU instead of being copied through Xvfb, so the card boosts as it would for a player, and repeated runs agree to about 0.03 ms per view. It needs passwordless sudo, Xorg with the NVIDIA driver, and `nvidia-settings`; without them it runs the command unchanged and says so. `STEADY_GPU_BUS` picks the card's PCI bus id.

On a machine shared with other GPU work, hold a lock around it, since another program rendering at the same time inflates GPU time:

```sh
flock ~/.cache/shooter-fidelity/gpu.lock tools/steady.sh tools/benchmark.sh --out after.json
```

Read GPU time, not frames per second. Under Xvfb each frame is also copied through the CPU to the virtual display, about 8 ms at 1080p, which caps wall-clock numbers near 60 to 100 fps even when the GPU is idle half the frame.

### The gate

`just perf-gate` runs the benchmark twice on Medium under `tools/steady.sh`, and `tools/perf_gate.py` takes each view at its better run and fails if a map's worst view is over its budget in `docs/perf/budgets.json` or more than 5% slower than the baseline's worst view. `just perf-gate low,medium,high` checks every preset. The budgets apply only on the card they are written for (`adapter`); on another card only the regression check runs, against baseline rows from that card. `just ci` ends with the gate on a machine with an NVIDIA GPU and skips it, with a note, elsewhere, so GitHub's runners (no GPU) never run it.

### Where a frame's time goes

`godot/tests/profile_frame.gd` holds one benchmark viewpoint and turns one thing off (or swaps it for a cheaper setting) at a time: antialiasing, MSAA, ambient occlusion, glow and its levels and upscale, fog and volumetric fog, the grade, sun shadows and their filter, splits, atlas, and reach, the roughness limiter, anisotropic filtering, the lens pass, the HUD, the first-person weapon, characters (hidden, shadowless, frozen, lowest LOD, plain material), the render scale, the map's decals, particles, props, skyline, detail chunks, and set dressing, contact shadows, world-surface detail and wetness, lens dirt, TAA in place of SMAA, and live omni and spot lights, reflection probes, GPU particles, multimeshes, SDFGI, SSIL, and screen-space reflections.

```sh
tools/steady.sh env PROFILE_MAP=breakwater PROFILE_VIEW=1 PROFILE_PRESET=medium \
  godot --path godot --resolution 1920x1080 --audio-driver Dummy \
  --script res://tests/profile_frame.gd
```

It measures each variant in several short rounds, each beside a measurement of the full frame, and prints the median difference: GPU time drifts over a run, and other programs inflate a stretch of frames now and then. Within a round it takes the median frame, so a shader compile on a variant's first draw does not skew it. The last line, "nothing changed", shows the noise left.

| Variable | Effect |
| --- | --- |
| `PROFILE_MAP` | a map of `benchmark.gd` (default `breakwater`) |
| `PROFILE_VIEW` | the viewpoint's index (default 0) |
| `PROFILE_AT` | `x,y,z,yaw,pitch` (feet, degrees): this view instead of a benchmark viewpoint |
| `PROFILE_PRESET` | `low`, `medium`, or `high` (default `medium`) |
| `PROFILE_ROUNDS`, `PROFILE_FRAMES` | rounds per variant (default 4) and frames per round (default 90) |
| `PROFILE_ONLY` | only variants whose label contains this text (several separated by `\|`) |
| `PROFILE_SHADER` | `res://shaders/a.gdshader=/path/a_new.gdshader,...`: one variant that swaps those shaders' code (separate variants with `;`), to price a shader change in the same run |
| `PROFILE_HIDE` | `Path/A,Path/B`: one variant with those nodes of the map's scene hidden (separate variants with `;`) |

### Rain

What [the rain](art-direction.md#rain) costs on Breakwater, measured with `profile_frame.gd` (GTX 1660 Ti, a 1440×849 window, 2026-12-22, a shared machine, before the sun's shadows and the small props were cut back): the frame against the same frame with every part of it off, wet surfaces compiled out.

| View (`PROFILE_AT`) | Preset | Frame | Rain |
| --- | --- | ---: | ---: |
| `-34,0,-5,-90,-2` | Medium | 2.92 ms | 0.34 ms |
| `-12,0,8,-35,-4` | Medium | 3.43 ms | 0.56 ms |
| `-34,0,-5,-90,-2` | Low | 1.75 ms | 0.04 ms |

Wet surfaces are most of it (0.30 ms in the second view), the lens drops 0.09 ms, and the falling rain within the noise. The lens drops bend the picture, so on Medium they take a copy of the screen while any bead shows, which is most of their cost; High already takes one to sharpen, and Low draws plain beads without it. The budget is 0.7 ms on Medium.

### Effects in a fight

The benchmark's viewpoints never fire. `godot/tests/combat_fx.gd` with `FX_BENCH=1` stands the player before the terrace wall south of Breakwater's Harbour Street (the Testing Area's tall cover wall with `FX_MAP=testing`) holding the trigger on a range dummy, while four other shooters' rounds (traced as remote shots) land on the wall and a second dummy and a frag grenade goes off every two seconds, and prints GPU time idle and while firing at each preset (`FX_PRESETS`, `FX_FRAMES` default 360, `FX_OUT` for JSON). It only presses fire and traces remote shots, so it runs on older builds too: run it on `main` and on the branch, alternating, and compare the firing column. Without `FX_BENCH` it saves frame strips of blood, impacts, and holes into `FX_DIR`.

### Pictures for reviews

`godot/tests/capture_picture.gd` saves the screenshots lighting and post-processing reviews use: views into the sun, grazing surfaces, soldiers on the ground, consecutive frames of a slow turn (for shimmer), the screen feedback states, and eye adaptation over time (`CAPTURE_DIR`, `CAPTURE_PRESET`, `CAPTURE_ONLY`). `godot/tests/capture_viewmodel_light.gd` captures the first-person weapon in each kind of light at the hip and aimed, once more with the weapon hidden, and writes `light.csv` comparing the weapon's brightness with the world's around it (`CAPTURE_SPOTS` narrows it to named spots, such as `control_upper`).

## CPU time per system

The GPU benchmark holds still; a match's CPU cost comes from what moves. `tools/cpu_bench.sh` (or `just cpu-bench`) starts a dedicated server with bots in a background process, joins it at 1920×1080 on Medium, and prints each system's CPU time per frame on the client and per tick on the server. It stands at the spawn, or fights (`--play 1`, `bench_autoplay.gd`: it runs at the nearest enemy, shoots, throws grenades, switches weapons, and reloads), which is what makes a match hitch:

```sh
tools/steady.sh tools/cpu_bench.sh --mode hardpoint --bots 7 --play 1 --seconds 60 --out cpu.json   # a 4v4 with this client
```

Options: `--map`, `--mode` (default `tdm`), `--bots` (default 11), `--seconds` measured (default 20), `--warmup` (default 5; unused with `--play 1`, which measures from the moment the match starts), `--play`, `--preset` (0 Low, 1 Medium, 2 High; default 1), `--scale` (render scale, default 1; a small one takes the graphics card out of the frame), `--ablate` (`bench_ablation.gd`: switches one part of the match off in short blocks between plain ones and prints what each saves), `--out`.

- Rust systems time themselves with `crate::profile::scope("name")` (`rust/game/src/profile.rs`), and GDScript wraps a block in `CpuProfile.begin(&"name")` and `CpuProfile.end()`. Profiling is off unless the bench or `SHOOTER_CPU_PROFILE` turns it on, so a scope costs one atomic load in play. Names under `body/` and `bots/` run inside others.
- The client's totals are timed from the scene tree's own signals: the process step from `process_frame` to the renderer's `frame_pre_draw` (every `_process`, animation trees, deferred calls), and the physics step from `physics_frame` to `process_frame`. Godot's `TIME_PROCESS` monitor is not used: it includes drawing and waiting on the display.
- Every client time is the main thread's own CPU time (`CpuProfile.cpu_usec`, Linux's per-thread clock), so other programs, a slow disk, and the graphics driver's waits are not in it. The one exception is frame pacing (below), which also gives wall time: what a player sees.
- Each run starts with empty settings, logs, and shader caches in memory, as a player's first match does. `CPU_BENCH_DATA=<folder>` keeps them there instead: run twice with it for a later match.
- Without a sound card Godot uses its dummy sound driver, which mixes 93 ms of sound at a time and holds the audio lock for 5 to 18 ms while it does. The game waits for a mix that outlasts a frame (`mixer_fence.gd`), so under that driver about nine frames a second stall for no reason a player would meet: 100 to 160 hitches a minute by wall time against 3 or 4 with a real driver, and 5 to 8 ms on the 99th percentile. CPU time is not affected. For frame pacing name a real driver, `CPU_BENCH_AUDIO=ALSA` or `PulseAudio`; a graphics card's HDMI output with nothing plugged in will do.
- The bench also prints the mean frame by part (process step, physics steps, drawing, the rest of the engine).
- HUD pieces are timed one by one as they redraw, with how often each did.
- The process step is also split by subtree: a marker node before each child of the root, the map, and the map's canvas layers times what each subtree cost, since Godot processes nodes of one priority in tree order. What runs after every node (deferred calls, skeleton updates) is its own row.
- The dedicated server writes the same report every two seconds to the file `SHOOTER_CPU_PROFILE` names, so a server alone can be profiled: `SHOOTER_CPU_PROFILE=server.json godot --headless --path godot -- --server --map breakwater --bots 12 --bot-skill normal --auto-start`.
- Each row gives the mean, the median and 95th percentile over frames (or ticks), calls per frame, and the longest call. Read the medians on a shared machine: one stalled frame moves a mean.

### Hitches

`tools/cpu_bench.sh` ends with frame pacing (`bench_hitches.gd`): the median, 95th, 99th, and 99.9th percentile, and worst frame, in wall time and in CPU time, and the longest hitches with what was in each: the slowest systems, subtrees, shader compiles, memory, and what had just happened ("first kill", "switch to m1911"). A hitch is a frame at least twice the median of the 60 frames on each side of it and 4 ms longer.

Compare CPU time between builds, alternating runs of the two. Wall time belongs to whatever else the machine is doing: a disk that stalls or a busy processor shows up as the game's hitch. Two 60-second runs of one build on a busy machine agreed to 3% on the median frame's CPU time and on the HUD's drawing, but the tail is a handful of frames and moves far more (99th percentile 56 ms in one, 143 in the other), so only a large change in it, seen in every run, means anything. Other work on the machine also makes the same code slower (shared caches and a lower clock): under a load of 30 to 45 on 20 threads the median frame's CPU time read half as high again. Instructions per frame hardly care (`perf stat -e instructions:u -t <main thread>` for the length of the match, divided by its frames): runs of one build differ by up to 8%, because the fights differ.

In Search and Destroy (4v4 on Breakwater, cold caches, Medium, a real sound driver, a machine with a load of 25 to 70), 2026-12-22, one run of each build, 600 seconds (14 rounds) before and 400 (9 rounds) after:

| | Before | After |
| --- | ---: | ---: |
| Longest frame of the match | 3095 ms | 131 ms (its first frame; 95 after that) |
| Longest frame, CPU time | 83.8 ms | 56.8 ms (its first frame; 29.8 after that) |
| Frame a killcam starts in | 55 to 98 ms, 8 of 8 | none long enough to count as a hitch |
| Frame a killcam ends in | 28 to 74 ms, 8 of 8 | 2 counted, 28 ms (17 to 19 CPU) |
| Hitches a minute, CPU time | 6.7 | 4.4 |
| Pipelines compiled in play (surface, draw) | 5, 5 | 0, 2 |

The frames over 50 ms left after that one are about four fifths waiting: for the graphics card, or for a turn on a processor other work was using.

### "Jolt job system exceeded the maximum number of jobs"

Headless bot runs and tests with `--fixed-fps` print this warning once per process. It is harmless and players never see it. Jolt hands its jobs to Godot's worker threads, and a finished job's slot is only freed once the worker task that ran it has been collected; when ticks run back to back, faster than real time, the finished ones pile up to the limit of 2048. Jolt then waits 0.1 ms, frees them, and goes on, with the same result. At real speed (client and server, ten minutes) it does not happen.

### What a match costs

Measure the build players run. The dev build (opt-level 1) is two to three times slower in Rust than the `ci` profile: build `cargo build --profile ci` and swap `target/ci/libshooter_game.so` in for `target/debug/libshooter_game.so` for the run. That is enough: a full release export (Godot's release template, the `release` profile with link-time optimization) measured the same as the editor's binary with a `ci` library, 6.2 to 7.0 ms of CPU time a frame in three runs against 6.2 to 6.8.

A 4v4 Hardpoint on Breakwater for 60 seconds, `--play 1`, 1080p Medium on the reference card, 20-thread desktop CPU with little else running, `ci` profile, a real sound driver, 2026-12-21, three runs:

| Main thread, CPU time | Runs |
| --- | ---: |
| Whole frame, median | 6.9, 7.5, 7.2 ms |
| 95th percentile | 10.4, 10.9, 10.5 ms |
| 99th percentile | 13.0, 13.3, 12.9 ms |
| Process step, median | 2.7, 3.0, 2.8 ms: the local player 0.55, other players 0.5, deferred calls and skeleton updates 0.9 |
| Physics steps, median per frame | 0.8 ms: 0.5 a tick for scripts and 0.3 for the engine, a little over one tick a frame |
| Drawing, mean | 3.3, 3.5, 3.4 ms: 2.1 to 2.2 the 3D view, 0.7 the HUD's redraws |

By wall time the median frame was 8.6, 9.2, and 8.8 ms (101 to 109 frames a second), because the card needs 8.5 to 9.3 ms for a frame of a fight: on a GTX 1060 at Medium the graphics card, not the processor, sets the frame rate. Smoke, explosions, and close walls make a fight's frame dearer than the benchmark's still views.

The dedicated server's tick takes 0.8 ms of its 8.33 with eight players.

Input is read at the start of the frame that shows it, so the game adds no frame of its own. From an injected mouse move to changed pixels on the display server took 24 to 26 ms in the median at about 110 frames a second without vsync (1080p Medium, in a match), and firing 2 to 4 ms more, since a shot waits for the next 120 Hz tick. That is half a frame of waiting for the frame to start, the frame on the processor and the card, Godot's queue of two frames, and the display server; capping the frame rate or adding swapchain images did not shorten it. Only a shorter frame does.

What keeps the client cheap:

- **The HUD redraws only what changed** (`godot/scripts/ui/redraw.gd`). A piece that calls `queue_redraw()` every frame builds its text, plates, and arcs again every frame, and drawing the HUD that way was a third of the main thread's work in a 4v4 Hardpoint match. Hand `Redraw.when_changed` everything `_draw` reads instead, and give something that never changes (the minimap's frame) an item of its own. Drawing the HUD went from 8.1 and 8.4 ms of CPU time a frame (two runs) to 4.1, 4.2, and 4.7 (three), and from about 15 redraws a frame to 5. What still moves every frame, the minimap's icons and the objective markers, is drawn once per look and then only moved (`godot/scripts/ui/stamps.gd`). Antialiased polygons are the dear part (12 to 40 µs each); a line of text is about 1 µs. The Hardpoint zones' floor outlines are drawn and packed into the decal atlas when the match starts, not when the zone moves.
- **Hit zones are posed lazily** (`rust/game/src/hitbox_rig.rs`). A remote player's shapes move only when something is about to test against them (`hitbox_rig::sync_all`, called by every hitscan, melee, and blast query) or every 100 ms. A shape placed for a query goes to the physics server directly, because a node's transform reaches the server only when the tree flushes transform changes. Placing every shape each rendered frame cost about 1.1 ms of the median frame (3 ms in a busy one).
- **Characters animate by distance and visibility** (`SoldierRig::animation_interval`), the way Call of Duty's engines animate distant characters less often: every frame within 20 m, 30 times a second to 40 m, 20 beyond, and 10 off screen. A skipped frame skips the animation tree, the poser, and the skeleton update together. Hit zones come from the simulation, never from this animation, so nothing a shot can hit changes. Deaths and revivals always draw at once.
- **A match is made ready behind the loading screen** (`godot/scripts/net/match_warmup.gd`), as Call of Duty precaches a map's weapons, effects, and sounds. Godot forgets a resource, and the shader a material made in code compiled to, as soon as nothing uses it, so the second frag of a match could go back to the disk and the compiler. The warm-up reads every sound, effect, weapon, and icon a match can use and holds them, then plays each effect once in front of the camera with two soldiers, every gun, and every attachment. A server and the headless tests skip it. Every look a match can reach has to be drawn there, including the ones a single setting adds: an ACOG or a riflescope cuts the first-person arms out of its lens with a second copy of the character shader, and compiling that copy at the first aim froze the game for 2.6 to 3.2 seconds with cold caches, until 2026-12-22 (`FpsPlayer.rehearse_lens`). After a new build or driver, that was every player's first ACOG, or the first killcam of someone who had one. A hot barrel's smoke (17 to 46 ms) and the name over a player are drawn there now too.
- **Sounds are found once for everyone** (`audio::variations`). Finding a sound's files takes a dozen questions to the file system, and the first shot each player fired with each gun did that and read the gun's scene, 6 to 8 ms in a fight. `CorpseYard::prepare` asks for every gun's shot and handling sounds behind the loading screen.
- **An animation tree is told only what changed** (`TreeValues` in `rust/game/src/character/rig.rs`). Setting a tree's parameter costs a name lookup and a call into the engine, and most of a soldier's parameters stay the same from frame to frame.
- **Bodies and dropped guns are used again** (`rust/game/src/character/corpses.rs`). Building a soldier or a gun in a fight is a hitch, so the corpse yard keeps 12 spare bodies and two of each gun, hands them out on a death or a weapon switch (fitting the attachments asked for), and takes them back when they sink into the ground.
- **Killcams keep their players** (`Cast` in `rust/game/src/net/killcam.rs`). Every killcam made eight soldiers in the frame it started and freed them in the frame it ended. They are made once, while nobody can move, reused, and dressed one at a time over the second before the replay.
- **Nothing reads a mesh back from the graphics card in a fight.** Measuring where a hand holds a gun is done once per kind of gun and shared; the hit-zone overlay (F4) builds its meshes only when it is shown.

In 60 seconds of a 4v4 Hardpoint on Breakwater (`tools/cpu_bench.sh`, cold caches), these and the HUD's redraws together (they were measured as one change) took hitches by CPU time from 28 and 40 a minute (two runs) to 14, 8, and 7 (three), the time lost to them from 2.8 and 4.3 seconds a minute to 0.7, 0.35, and 0.27, and the worst frame from 398 and 533 ms to 224, 124, and 135. Those runs still had scorestreaks, since cut, and per-death killcams, which made some of the hitches left. Those are CPU times: waiting for a disk or for a turn on the processor is not in them.

The price is loading, once a session. The first match after starting the game took 30 and 32 seconds to join against 24 and 25 without the warm-up when no shader had been compiled yet, and 11.9 (twice) against 9.3 and 9.6 with them cached; every later match joined sooner, in 2.9 seconds against 4.4 to 7.0, because the files and shaders were still held. (Wall time, dev build, alternating runs on the reference card.)

## Graphics presets

The presets live in `godot/scripts/graphics.gd`. The `Settings` autoload applies them to the viewport and to every map's `WorldEnvironment` and sun as they load. Presets only turn effects down: a map's authored look is what High shows. A map's look is its scene's Environment plus, for the maps listed in `godot/scripts/looks.gd`, that file's exposure, bloom, haze, and grade (see [art-direction.md](art-direction.md)).

| | Low | Medium (default) | High |
| --- | --- | --- | --- |
| Render scale | 77%, FSR 1 | native | native |
| Antialiasing | FXAA | SMAA | temporal (TAA), sharpened by the lens |
| SSAO (where the map uses it) | off | off | medium, full resolution |
| Glow (where the map uses it) | off | bilinear upscale | bicubic upscale |
| Volumetric fog, SDFGI, SSIL, SSR (where the map uses them) | off | off | on |
| Nodes in `graphics_high_only` | hidden | hidden | shown |
| Sun shadows | 2048 atlas, softest-cheapest filter, 50% reach, at most two splits | 4096, soft low, 80% reach, the map's splits | 4096, soft medium, full reach, the map's splits |
| Omni and spot shadow atlas | 1024 | 2048 | 4096 |
| Mesh LOD threshold | 2.0 (coarser sooner) | 1.0 | 1.0 |
| Anisotropic filtering | 2× | 4× | 16× |
| Lightmap sampling | bilinear | bilinear | bicubic |
| Mipmap bias | 0 | −0.35 | −0.25 |
| Lens (`scripts/lens.gd`), with "Lens effects" on | only while rounds pass close or after death (vignette, 0.13 ms then) | vignette, film grain, sun flare | vignette, film grain, sun flare and sun shafts, sharpening |
| Close-up detail on world surfaces (`WORLD_DETAIL`) | off | off | on |
| Soft gun smoke (`SOFT_SMOKE`) | off | off | on |
| Wet surfaces (`WORLD_WET`, wet maps only) | 1: dark, glossy, plain puddles | 2: also rings, reflections, run-off | 2 |
| Rain: near drops, far cards, splashes | 4,000, 300, 260, no drips | 8,000, 620, 900, drips | 12,000, 900, 1,500, drips |
| Drops on the lens (wet maps only) | plain | bend the picture | bend the picture |
| Set dressing's small detail (`map_*_detail`) | hidden | shown | shown |
| Combat effect pools | smallest | middle | largest (table above) |

Contact shadows under characters, the colour grade and health colour drain, eye adaptation (`scripts/eye_adaptation.gd`, rays on the CPU), and the first-person key light (`scripts/viewmodel_light.gd`) run on every preset; none costs measurable GPU time. Lens dirt rides the bloom, so Low, with no glow, has none, and neither does any preset with "Lens effects" off.

The lens is a full-screen pass over the 3D picture, under the HUD. On Medium it blends a vignette and grain without reading the screen (about 0.13 ms; `shaders/lens_lite.gdshader`). On High it also sharpens with a contrast-adaptive filter, which needs a copy of the screen (about 0.5 ms). With the sun on screen, High also draws sun shafts: sixteen taps per pixel toward the sun on the copy it already has (within the benchmark's noise on the GTX 1060, measured from two views facing the sun). The "Lens effects" setting, off by default, draws the vignette, grain, flare, and shafts; without it Medium has no lens pass at all, except for the moments Low draws too, and High only sharpens. The current numbers above were measured with it on.

Motion blur is a separate setting, off by default (`scripts/motion_blur.gd`, a compositor effect that blurs along the renderer's motion vectors). It costs about 0.45 ms on Low and 0.75 ms on Medium, motion vectors included.

The menu offers render scales of 50, 59, 67, 77, 85, and 100%. Picking a preset sets its own scale (77% on Low, native above), and the scale can then be changed on its own. Below native, Low upscales with FSR 1 (about 0.3 ms) and Medium and High with FSR 2 (sharper, but about 1.5 ms of fixed cost, so it only pays off on faster cards). FSR 2 brings its own temporal antialiasing, so SMAA and TAA are off while it upscales.
