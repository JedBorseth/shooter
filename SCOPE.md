# Scope

The game is a tight, competitive multiplayer shooter: 4v4 ranked Call of Duty,
with its movement and gunplay, three modes, and bots to fill the teams.
This page lists what is in
the game and what was cut on purpose. Build only what is listed under **In**.
Anything else needs the owner's yes first, even if Call of Duty has it.

## In

- **Movement:** sprint, slide, jump, mantle, ladders, and prone ([docs/movement.md](docs/movement.md)).
- **Rules:** the Call of Duty League's, 4v4 with friendly fire on ([docs/modes.md](docs/modes.md#where-the-rules-come-from)).
- **Weapons:** assault rifles, submachine guns, pistols, and the M40, with attachments, frag, smoke, and the knife ([docs/weapons.md](docs/weapons.md)). The rest stay in the code as [restricted items](docs/create-a-class.md#restricted-items): the light machine gun, marksman rifle, shotguns, launcher, flashbang, three perks, and one wildcard.
- **Modes:** Hardpoint, Search and Destroy, and Domination ([docs/modes.md](docs/modes.md)).
- **Map:** Breakwater ([docs/maps.md](docs/maps.md)).
- **Saffron**, a second map built at the owner's request (2026-12-22). It is not
  played until the owner decides whether matches use one map or both.
- **Rain on Breakwater**, at the owner's request (2026-12-22): falling rain, wet ground and puddles, splashes and drips, and drops on the player's screen. Only for the eye and ear: it changes no rule, movement, or line of sight ([docs/art-direction.md](docs/art-direction.md#rain)).
- **Create-a-Class:** Pick 10, perks, and wildcards, everything unlocked from the start ([docs/create-a-class.md](docs/create-a-class.md)).
- **Minimap**, with a red dot for unsuppressed fire ([docs/art-direction.md](docs/art-direction.md#minimap)).
- **The final killcam** of a match or a Search and Destroy round ([docs/killcam.md](docs/killcam.md)).
- **The match as an event:** the opening in the countdown, calls, the result, the report with the winners' line-up, and a vote for the next match ([docs/modes.md](docs/modes.md#match-flow)). It keeps nothing between matches.
- **Bots** at three skills in all three modes ([docs/bots.md](docs/bots.md)).
- **Playing online:** a dedicated server, joined by typing its address; the launcher and the Docker server image ([docs/multiplayer.md](docs/multiplayer.md), [docs/server.md](docs/server.md)).
- **Settings, HUD, audio, and art** for all of the above.

Team Deathmatch and the Testing Area stay in the code for the tests that need a
plain match or a plain scene. No menu offers them.

## Cut on 2026-12-21, at the owner's request

Git history keeps all of it, here and below. Bring something back only when the
owner asks.

- Zombies: the mode, its menu page and co-op lobby, the zombies, hounds, and
  Big Cat, the barriers, doors, traps, perk machines, mystery crate, forge,
  alt ammo, and power-ups, and their netcode, navigation, art, and audio.
- Warehouse, the map Zombies was played on.
- Free-for-all, Gun Game, and Capture the Flag; Team Deathmatch and the Testing
  Area as something to play; Free Roam.
- Scorestreaks: the UAV, Counter-UAV, and Care Package, and the perks that only
  served them (Hardline, Ghost, Hard Wired, Engineer).
- XP, levels, and every unlock.
- Weapon mounting.
- 6v6, the killcam on every death and its skip setting, and Hardpoint's
  overtime.
- Custom games: the game settings editor, its presets, and bots per team.
- The level-building add-ons only Warehouse used, or nothing did: Cyclops
  Level Builder, FuncGodot with its TrenchBroom setup, and ProtonScatter.

## Cut on 2026-11-26 and 2026-11-27

- Accounts (Nakama), parties, Quick Play, ranked servers, the server allocator, and private matches.
- The master server, the Internet server list, and LAN discovery.
- Slamcity, Nuketown, and the Zombies arena.
- The Airstrike, Sentry Gun, Guided Missile, and Attack Chopper.
- Prestige, camos, calling cards, challenges, and the Career page.
- Spectators and the caster's view.
