# Settings

The Settings screen (Settings on the title screen, or in the pause menu)
follows the options Call of Duty exposes on PC, Black Ops 6 and Modern Warfare
III first, and offers only what the engine honours. It has five tabs:
Controls, Keybinds (Button layout while a controller plays), Graphics, Audio,
and General (LB and RB, or Page Up and
Page Down, step between them). Picking a setting shows what it does in the
pane beside the list. Every change applies at once and saves itself shortly
after (0.75 s) to `user://settings.cfg`; Reset to Default (R, or Y on a
controller) asks first, then puts every setting and keybind back. Its look
is in [art-direction.md](art-direction.md#pause-menu-and-settings).

The settings live in `godot/scripts/settings.gd` (autoload `Settings`: the
defaults, allowed ranges, and how each applies), and the menu is
`godot/scripts/pause_menu.gd`. `godot/tests/settings_test.gd` checks loading,
saving, and the ranges.

## Controls

| Setting | Values (default) | What it does | Call of Duty |
| --- | --- | --- | --- |
| Input device | Automatic, Keyboard & mouse, Controller (Automatic) | The device that plays, one at a time. Automatic follows the one being used; picking one locks the other out of play | CoD on PC has one input device at a time, picked in the menus (Aiming Input Device in Black Ops 6). Following the one in use is ours |
| Sprint | Toggle, Hold (Toggle) | Toggle: a press starts it. Hold: it lasts while the button is down, and picks up again by itself after a shot or a corner | Sprint/Tactical Sprint Behavior |
| Crouch | Toggle, Hold (Toggle) | Hold: down while the button is, and it never drops to prone (prone has its own key) | Crouch Behavior |
| Aim down sights | Hold, Toggle (Hold) | Toggle: each press raises or lowers the sights; a sprint, a weapon switch, and death lower them | Aim Down Sight Behavior |
| Mouse sensitivity | 0.1 to 5 (1.00) | Turn per mouse movement | Mouse Sensitivity |
| Aim sensitivity | 0.3 to 2× (1.00×) | Turn speed aiming down unmagnified sights, as a share of the above, on top of the zoom's own scaling (Relative, in Call of Duty's terms) | ADS Sensitivity Multiplier, Low Zoom |
| Scope sensitivity | 0.3 to 2× (1.00×) | The same through a scope or the ACOG (sights that show less than 60% of the view) | ADS Sensitivity Multiplier, High Zoom |
| Invert mouse Y | off | | Invert Vertical Look |
| Look speed | 1 to 14 (7) | Right stick turn speed; each step 20% faster, level 6 turning at the base 200° a second across and 150° up and down. Each level shows its band (Very low to Very high) | Horizontal/Vertical Stick Sensitivity (Black Ops Cold War onward, 1 to 14) |
| Aim sensitivity, Scope sensitivity | 0.3 to 2× (1.00×) | As the mouse's two, for the right stick | ADS Sensitivity Multiplier, Low and High Zoom |
| Aim response curve | Standard, Linear, Dynamic (Standard) | Standard raises deflection to the curve strength; Linear turns in step with the stick; Dynamic is an S-curve (smoothstep), fine at first and quick through the middle (`look::StickResponse`) | Aim Response Curve Type |
| Curve strength | 1 to 3 (2.00) | The Standard curve's exponent | our own extra |
| Right stick deadzone | 2 to 30% (10%) | Radial inner deadzone of the look stick | Right Stick Min |
| Left stick deadzone | 2 to 40% (12%) | The movement actions' deadzone | Left Stick Min |
| Trigger deadzone | 0 to 60% (25%) | How far a trigger pulls before it fires or aims | Left/Right Trigger Deadzone (one value for both here) |
| Invert Y axis | off | The right stick | Invert Vertical Look |
| Aim assist | on | See below | Aim Assist (the types are left out by decision) |
| Vibration | on | Shots, hits, and explosions | Controller Vibration |
| Button prompts | Auto, Xbox, PlayStation (Auto) | Which controller's button images prompts show (see Button prompts in [art-direction.md](art-direction.md)) | Controller button prompt type |

The controller heading shows the connected controller's name, or that none
is connected.

Hold and toggle are this machine's business: `rust/game/src/button_modes.rs`
turns the player's fingers into the presses the simulation expects, so the
server, prediction, and the movement rules are the same for everyone.
`godot/tests/button_modes_test.gd` holds and taps each one on a live server.

### Input device

The device that plays has the gameplay actions; the other device's bindings
are taken off them, so it cannot move, aim, or fire. Menus (`ui_*`) and a few
shared actions (pause, chat, team chat) take both, so
either device can always reach the menu.

Automatic, the default, follows the device being used
(`godot/scripts/ui/input_notice.gd`):

- **In a menu** any press hands play to that device: start a match with the
  mouse and the mouse plays it, whatever else is plugged in.
- **In a match** a button, trigger, key, or click hands play over once the
  other device has been idle for a second with nothing held down, and that
  first press counts. A stick never does, however far it leans, nor does
  moving the mouse. So a drifting or knocked controller cannot take a mouse
  player's fight, and a bumped mouse cannot take a controller player's.
  Call of Duty is [reported](https://sportskeeda.com/esports/how-play-warzone-2-using-controller-pc)
  to hold the device for the whole match; ours lets go of an idle one, so a
  player who starts on the wrong device is never stuck with it.
- **Aim assist** goes with the device that plays: on with the controller, off
  the moment a key or click takes over.

A short notice low in the middle of the screen, clear of the match bar and the
crosshair, says when a controller connects or disconnects, and when someone
plays with a device they locked out. In play, prompts follow the device that
plays; menu footers follow the device used last.

### Aim assist

Call of Duty's controller aim assist, with only its parts
(`rust/sim/src/look.rs`, `AimAssistParams::default`). Mouse aiming never gets
it. It works on enemies within 80 m, fading from 55 m.

- **Slowdown.** The stick turns slower with the crosshair on or near an
  enemy's body: 0.65 x at the hip, 0.5 x aimed. The area round the body is
  four times its radius, and at least 2° past it so distant enemies get some.
- **Rotational.** While the player moves or looks, the view follows 45% of
  the enemy's motion relative to the camera, toward the upper chest, so
  strafing past an enemy, or an enemy strafing, keeps the crosshair with them.
- **No snap.** Starting to aim never pulls the view onto an enemy.
- **Smoke.** An enemy hidden by a smoke grenade's cloud gets no assist, so
  the stick never gives away a player the eye cannot see. Modern Warfare 4
  turned its aim assist off through smoke for the same reason.
- The assist stays on one enemy until another is 40% nearer the crosshair.

Targets are marked by an `AimAssistTarget` node on each body
(`rust/game/src/aim_assist.rs`). There is one tuning; the setting only turns
aim assist on or off. Call of Duty's assist types (Precision, Focusing, and
so on) are left out by decision.

## Keybinds and controls

The second tab follows Input device, as Call of Duty splits its Keyboard &
Mouse and Controller tabs.

With keyboard and mouse it is **Keybinds**: every gameplay action can be
rebound; choose a binding, then press a key or mouse button; Esc or B
cancels. A key already used by another action swaps with it. Each row also
shows the action's controller button under the current controller layout.
The defaults are in `godot/project.godot` and the list in
`Settings.REBINDABLE`.

With a controller it is **Button layout**: Call of Duty's controller presets
instead of free remapping, over a read-only map of every button (what it
does, its name, its glyph) that updates as the presets change. Gameplay
prompts follow the layout, because they read the
input map. The presets are in `godot/scripts/controller_layouts.gd`; they move
only the face buttons, bumpers, triggers, and stick clicks, as Call of Duty's
do; the D-pad, View, and Menu stay put.

| Setting | Options (default) | What it does | Call of Duty |
| --- | --- | --- | --- |
| Button layout | Default, Tactical, Bumper Jumper, Bumper Jumper Tactical, Lefty (Default) | Tactical: crouch on R3, melee on B. Bumper Jumper: jump on LB, tactical on A. Bumper Jumper Tactical: both. Lefty: fire and aim, lethal and tactical trade sides | Button Layout Preset (Black Ops 2 onward, Modern Warfare 2019 onward) |
| Stick layout | Default, Southpaw, Legacy, Legacy Southpaw (Default) | Southpaw swaps the sticks. Legacy: left stick forward, back, and turn; right stick strafe and look up and down. Legacy Southpaw mirrors it. The Southpaw layouts swap the stick clicks too, so sprint stays on the walking stick | Stick Layout Preset |
| Flip triggers and bumpers | off | Each bumper swaps with the trigger on its side, on any layout | "Flipped" layouts (Black Ops), Flip L1/L2 with R1/R2 (Modern Warfare) |

Call of Duty also ships Stick and Move, Charlie, Nomad, Brawler, and
One-Hand Gunslinger presets. They are left out until their exact maps are
confirmed from the games' own menus; published sources disagree on them. The
trigger deadzone applies to whichever actions the layout puts on a trigger.

The table below is the default layout.

| Action | Keyboard and mouse | Controller |
| --- | --- | --- |
| Move | W A S D | Left stick |
| Look | Mouse | Right stick |
| Jump (and mantle, vault) | Space | A |
| Sprint (a toggle; hold breath while scoped) | Shift | L3 |
| Crouch / slide (a toggle; hold for prone) | C | B |
| Prone | Ctrl | (hold B) |
| Fire | Left mouse | RT |
| Aim | Right mouse | LT |
| Reload | R | X |
| Interact | F | X (shares reload) |
| Melee | V | R3 |
| Lethal (frag) | G | RB |
| Tactical (flashbang or smoke) | Q | LB |
| Switch weapon | Mouse wheel, 1 (primary), 2 (secondary) | Y |
| Inspect weapon | I | D-pad down |
| Loadout (class menu) | L | D-pad up |
| Scoreboard | Tab | Back |
| Pause | Esc | Start |
| Chat, team chat | Enter, Y | |

The movement and weapon rules behind each are in [movement.md](movement.md)
and [weapons.md](weapons.md).

## Graphics

| Setting | Values (default) | What it does | Call of Duty |
| --- | --- | --- | --- |
| Field of view | 80 to 120° (102°) | Horizontal field of view at 16:9; the weapon keeps its own, so it never stretches | Field of View |
| Aimed field of view | Affected, Independent (Affected) | Affected: sights zoom from the player's own view. Independent: they zoom from 80°, the same for everyone. Look speed follows whichever shows | ADS Field of View (Independent by default there; most ranked players pick Affected) |
| Brightness | 0 to 100 (50) | The world's brightness, half a stop either way, in the tonemap pass (free); the HUD and menus keep theirs | Brightness |
| Fullscreen | on | Fill the screen instead of a window | Display Mode |
| VSync | off | Match frames to the display; costs input delay | VSync (competitive players turn it off) |
| Frame rate limit | Unlimited, 60, 120, 144, 165, 240 (Unlimited) | Cap the frame rate | Custom Frame Rate Limit |
| Graphics preset | Low, Medium, High (Medium) | Shadows, lighting, and effects in one choice; picking one also sets the render scale (77% on Low, native above) | Quality Presets |
| Render scale | 50, 59, 67, 77, 85%, Native | Draws the 3D world at that share of the window and upscales it (FSR 1 on Low, FSR 2 above); the HUD stays sharp | Render Resolution and upscaling |
| Motion blur | off | Blurs fast camera turns | World and Weapon Motion Blur |
| Lens effects | off | Vignette, a little film grain, sun flare, and dirt on the lens | Film Grain |

Motion blur, film grain, the vignette, lens dirt, and VSync are off and
fullscreen is on out of the box, as competitive players set Call of Duty. A
settings file saved before these were the defaults moves to them once
(`godot/scripts/settings_upgrade.gd`); everything else in it is kept.

What each preset changes, and the frame budget it is held to, is in
[performance.md](performance.md) (`godot/scripts/graphics.gd`).

## Audio

| Setting | Values (default) | What it does | Call of Duty |
| --- | --- | --- | --- |
| Master, Weapons, Effects, Footsteps, Voice, Ambience, Interface | 0 to 100% (100, 80, 80, 90, 80, 60, 70) | Bus volumes. Voice is battle chatter, the squad radio, command, and a jump's grunt | Master, Music, Dialogue, Effects volumes (Voice is Dialogue) |
| Audio mix | Headphones, Speakers, Competitive, Night (Headphones) | Panning width, bus offsets, and Master compression per mix (`Settings.AUDIO_MIXES`). Speakers narrows the stereo; Competitive widens it, brings footsteps up 4 dB, turns ambience down 9 dB and weapons 3 dB, and compresses; Night turns gunfire and explosions down 6 dB and compresses everything, for playing quietly | Audio Mix presets (Home Theater, Headphones, Night Mode, ...) |
| Subtitles | off | Caption lines bottom centre for calls and sound cues (`godot/scripts/ui/captions.gd`) | Subtitles |

Subtitles caption every voice line with its speaker (a player's name, or
Command; `VoiceLines.TEXT`), and the audio cues that no banner already shows:
the 30-second time warning (`MatchStings.CAPTIONS`). A line captions itself
with `Settings.caption(speaker, text)`; it shows only while Subtitles is on. The buses are in [audio.md](audio.md).

## General

| Setting | Values (default) | What it does | Call of Duty |
| --- | --- | --- | --- |
| Player name | text (Player) | The name in the kill feed and on the scoreboard | Display name |
| Camera motion | on | Head bob and strafe tilt while moving | Camera Movement |
| Show FPS counter | off | Frame rate, top right | Telemetry, FPS Counter (off by default) |
| Team colours | Default, Protanopia, Deuteranopia, Tritanopia (Default) | Your side's and the enemy's colour everywhere they appear: match bar, kill feed, scoreboard, minimap, objective markers, mode HUDs, chat (`godot/scripts/ui/team_colours.gd`) | Color Customization, HUD Color Palette (protanopia, deuteranopia, tritanopia) |
| HUD size | 80 to 125% (100%) | Scales the corner pieces (health, ammo, match bar, minimap, kill feed, points, prompts) about the screen corner each is anchored to, margins included (`Settings.fit_hud`) | HUD size / Magnified HUD preset (Black Ops 6) |
| HUD opacity | 30 to 100% (100%) | Fades the same pieces; the crosshair, hit markers, and damage indicators keep theirs | Black Ops 6 has crosshair and minimap opacity; one slider here |
| Crosshair | Dynamic, Static, Dot (Dynamic) | Dynamic opens with the weapon's real spread; Static holds still; Dot is a single point | Crosshair options (static or dynamic) and Center Dot |
| Crosshair colour | White, Green, Cyan, Yellow, Pink (White) | It still turns red on an enemy, so no red is offered | Crosshair colour |
| Crosshair size | 50 to 200% (100%) | The crosshair only; hit markers keep theirs | |
| Rotate minimap | on | The minimap turns with the player, who always faces up; off keeps north at the top | Minimap Shape and Rotation |

The palettes: Default is blue against red. Protanopia and deuteranopia keep a
blue and move the enemy to an orange from Okabe and Ito's colour-blind-safe
set (a lighter orange for protanopia, which sees red light as dim).
Tritanopia, which confuses blue with green, uses teal against a pinkish red.
Black Ops 6 also lets players pick each colour by hue and adds a world colour
filter; neither is offered.

A new HUD piece joins the size and opacity settings with
`Settings.fit_hud(piece)` once it is in the tree. Pass `own_fade = true` if
the piece animates its own `modulate`. A full-screen piece that draws its
corners itself must read the screen size from `get_viewport_rect()`, not its
own `size`, when it sizes things.
