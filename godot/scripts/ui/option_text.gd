extends RefCounted
## The words on the Options screen: what each tab holds, and what each setting
## does, for the description pane beside the list (`pause_menu.gd`).
##
## Load it with `preload`; everything here is constant.

## What each tab holds, shown before a setting is picked.
const TAB_INTROS: Array[String] = [
	(
		"What you play with, and how it aims. The device you don't pick is locked out"
		+ " of play until you pick it here."
	),
	(
		"Every action's key or mouse button. The controller column follows the button"
		+ " layout, which you pick here while Input device is Controller."
	),
	"Display and quality. Every change applies right away.",
	"Volume for each kind of sound, and how it is mixed.",
	"Your name, and what the screen shows while you play.",
]
## The bindings tab's intro while a controller plays.
const PAD_LAYOUT_INTRO := (
	"Pick a button layout and a stick layout. The map below shows where every action"
	+ " sits, and prompts in play follow it."
)
## What each setting does, for the pane beside the list.
const DESCRIPTIONS := {
	&"button_layout":
	(
		"Where actions sit on the controller. Tactical puts crouch on the right stick click"
		+ " and melee on B, so you slide without leaving your aim. Bumper Jumper puts jump on"
		+ " the left bumper and the tactical on A; Bumper Jumper Tactical does both. Lefty"
		+ " fires with the left trigger."
	),
	&"stick_layout":
	(
		"Which stick moves and which looks. Southpaw swaps them, clicks included. Legacy"
		+ " walks forward, back, and turns on the left stick, and strafes and looks up and"
		+ " down on the right; Legacy Southpaw is its mirror."
	),
	&"trigger_flip":
	(
		"Swaps each bumper with the trigger beside it, so you fire with the right bumper"
		+ " and aim with the left. Works with every button layout."
	),
	&"input_device":
	(
		"Play with keyboard and mouse or with a controller. The other one is locked out"
		+ " while you play, so nothing switches by accident and aim assist stays with"
		+ " controllers. Menus and pause work with both."
	),
	&"mouse_sensitivity": "How far the view turns for each movement of the mouse.",
	&"ads_sensitivity":
	"Turn speed while aiming down sights, as a share of your normal sensitivity.",
	&"invert_mouse_y": "Moving the mouse forward looks down instead of up.",
	&"stick_sensitivity_level": "How fast the right stick turns the view. Each step is 20% faster.",
	&"stick_deadzone":
	"How far the right stick must move before the view turns. Raise it if the view drifts.",
	&"move_deadzone":
	"How far the left stick must move before you walk. Raise it if you creep on your own.",
	&"trigger_deadzone": "How far a trigger must be pulled to fire or aim. Lower is quicker.",
	&"stick_response":
	(
		"How turn speed builds as you push the right stick. Standard is finer near the"
		+ " centre, Linear turns in step with the stick, and Dynamic is an S-curve: fine"
		+ " at first, quick through the middle."
	),
	&"invert_stick_y": "Pushing the right stick up looks down.",
	&"stick_curve":
	"How strongly the Standard curve holds back small movements. Higher is finer near the centre.",
	&"aim_assist":
	(
		"With a controller, slows your aim over an enemy and follows them as you move."
		+ " In Zombies, starting to aim also pulls toward a nearby zombie."
	),
	&"rumble": "Controller vibration for shots, hits, and explosions.",
	&"button_prompts":
	(
		"Which controller's buttons prompts show. Auto matches the connected controller;"
		+ " keyboard keys and mouse buttons always show as they are."
	),
	&"fov":
	(
		"How much of the world you see across the screen. Wider shows more at the edges"
		+ " and makes targets smaller. Your weapon keeps its own field of view, so it never"
		+ " stretches."
	),
	&"fullscreen": "Fill the screen instead of running in a window.",
	&"vsync": "Match frames to the display to stop tearing. Adds a little input delay.",
	&"max_fps": "Cap the frame rate to keep the machine cooler and quieter.",
	&"graphics_quality":
	(
		"Shadows, lighting, and effects in one choice. Lower presets run faster on older"
		+ " graphics cards."
	),
	&"render_scale":
	"Draws the 3D world at a lower resolution and scales it up. The HUD stays sharp.",
	&"motion_blur": "Blurs fast camera turns.",
	&"lens_effects": "Darkens the corners of the picture and adds a little film grain.",
	&"master_volume": "Every sound in the game.",
	&"weapons_volume": "Gunfire, reloads, and weapon handling.",
	&"effects_volume": "Impacts, explosions, and other effects.",
	&"footsteps_volume": "Footsteps, yours and everyone else's.",
	&"ambience_volume": "Wind, city noise, and other background sound.",
	&"ui_volume": "Menu clicks and HUD sounds.",
	&"audio_mix":
	(
		"Headphones keeps full stereo. Speakers narrows it. Competitive also evens out loud"
		+ " and quiet sounds so footsteps carry. Night turns gunfire and explosions down"
		+ " and evens everything out, for playing quietly."
	),
	&"subtitles": "Captions for calls and sound cues, such as the 30-second warning.",
	&"player_name": "The name other players see in the kill feed and on the scoreboard.",
	&"camera_motion": "Head bob and weapon sway while you move.",
	&"show_fps": "Shows the frame rate in the corner of the screen.",
	&"skip_killcams":
	(
		"Respawn without watching the replay of each death. The kill that ends a round or"
		+ " the match still plays for everyone."
	),
	&"team_colours":
	(
		"Your side and the enemy's on the HUD, minimap, kill feed, and objectives. The"
		+ " palettes for protanopia, deuteranopia, and tritanopia keep the two apart."
	),
	&"hud_scale": "Size of the HUD's corner pieces: health, ammo, score, minimap, and feeds.",
	&"hud_opacity": "How solid the HUD is. The crosshair and hit markers stay as they are.",
	&"minimap_rotates":
	"The minimap turns as you do, so you always face up. Off keeps north at the top.",
	&"bindings":
	(
		"Choose a binding, then press a key or mouse button. A key used by another action"
		+ " swaps with it."
	),
}

## What an action does where the controller's button map says it differently
## from the Keybinds list.
const PAD_DESCRIPTIONS := {
	&"reload": "Reload your weapon. Facing a weapon or the bomb, it picks up or uses that instead.",
	&"weapon_next": "Switch between your primary and secondary weapons.",
	&"move_forward": "Walk forward and back. Which stick depends on the stick layout.",
	&"move_left": "Step left and right. Which stick depends on the stick layout.",
	&"look_right": "Turn left and right. Which stick depends on the stick layout.",
	&"look_up": "Look up and down. Which stick depends on the stick layout.",
	&"pause": "Open the menu.",
}

## What each rebindable action does, for the pane beside the Keybinds list.
const BIND_DESCRIPTIONS := {
	&"move_forward": "Walk forward.",
	&"move_back": "Walk backward.",
	&"move_left": "Step to the left.",
	&"move_right": "Step to the right.",
	&"jump": "Jump. At a ledge or a low wall, jump to climb over it.",
	&"sprint": "Sprint. Crouch while sprinting to slide.",
	&"crouch": "Crouch, or slide while sprinting. Hold it to drop to prone.",
	&"prone": "Drop flat to the ground, or get back up.",
	&"fire": "Fire your weapon.",
	&"aim": "Aim down your weapon's sights.",
	&"reload": "Reload your weapon.",
	&"melee": "A quick melee strike.",
	&"lethal": "Throw your lethal grenade.",
	&"tactical": "Throw your tactical grenade: a flashbang or a smoke.",
	&"weapon_1": "Switch to your primary weapon.",
	&"weapon_2": "Switch to your secondary weapon.",
	&"streak_use": "Call in the scorestreak you have ready.",
	&"streak_next": "Pick which earned scorestreak comes next.",
	&"interact": "Pick up weapons and use objectives, such as planting or defusing the bomb.",
	&"inspect": "Look over the weapon in your hands.",
	&"loadout": "Open the class menu to change your loadout.",
	&"scoreboard": "Hold to show the scoreboard.",
	&"chat": "Send a message to everyone in the match.",
	&"team_chat": "Send a message to your team.",
	&"toggle_controls": "Show or hide the list of controls on screen.",
	&"refill_ammo": "Refill your ammo. Testing Area only.",
}
