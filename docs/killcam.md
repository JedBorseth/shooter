# Killcam

Ranked play has no killcam on a death. The kill that ends a match or a Search
and Destroy round still replays for everyone through the killer's eyes.
Timings follow Call of Duty's killcam script (`_killcam.gsc`, the same in Call
of Duty 4 and Black Ops 3). The rules are in `rust/sim/src/killcam.rs`,
playback in `rust/game/src/net/killcam.rs`, and the overlay in
`godot/scripts/net/killcam_hud.gd`.

After any other death you see your own body fall and the death card (who, with
what, from how far, and how much health they had left), then respawn on the mode's delay ([modes.md](modes.md#the-modes)); in
Search and Destroy you watch a living teammate instead. The Call of Duty
League's settings turn killcams off
([source](modes.md#where-the-rules-come-from)): a replay from the killer's
eyes gives away where they are.

## Kinds

| Kind | When |
| --- | --- |
| ROUND WINNING KILL | After a Search and Destroy round won by wiping out the other team |
| FINAL KILL | After the kill that ends a match, or the round that wins a Search and Destroy match |

Everyone sees both, dead or alive. An ending killcam needs a kill by a player
at most 8 s before the end; otherwise none plays (not for a suicide or a
fall). When the clock or the last point ends the match, the last kill before
it plays.

## Timings

| | Seconds | `_killcam.gsc` |
| --- | --- | --- |
| Shown before the kill | 5 | `camtime = 5.0` |
| Shown after the kill | 2 | `postdelay = 2` |
| Pause before it starts | 1 | `wait 0.35`, rounded up so the result reads first |
| Hold on its last frame | 1.5 | `wait 1.5` in Black Ops 3 |

It slows to a quarter speed around the kill
(`setSlowMotion(1.0, 0.25, ...)`): it eases in over the half second before,
holds a quarter second after, and eases back over 0.75 s. The server keeps
the round's result or the match's results up until it has played.

It cannot be skipped: everyone waits for it, and the next round or match starts
after it.

## How it plays

The replay costs no bandwidth. Snapshots already carry every player to every
client, so each client keeps the last 16 s of them (`killcam::Tape`), its own
state and the grenades and smokes included. The server only says which kill
to show (`GameEvent::Killcam`): killer, victim, tick, weapon and attachment,
cause, headshot, and the lag-compensation rewind the killer fired with, so
the replay draws everyone else as the killer saw them and the shot lands
where it did.

The client draws the replay with its own copies of the players, so the live
ones keep following the match underneath, hidden and silent. The copies are
kept from one killcam to the next (`Cast`): made during a countdown or a
round's freeze, dressed as the replay's players over the second before it
starts, and cleared in the next freeze, so a killcam starts and ends without
a long frame. The killer is
drawn from their eyes: their body hides, and the local first-person rig
plays their weapon, aim, reloads, switches, shots, and knife
(`ViewDriver`). Grenades fly and burst in the replay. Bodies that fall in it
go when it ends, and bodies already lying in the world hide while it plays.

## On screen

While a killcam plays, the rest of the HUD steps aside and
`killcam_hud.gd` draws:

- black bars at the top and foot, closing in as it starts, so it reads as a
  replay and not as play;
- in the top one, the title, with a thin line filling as the replay plays, and
  the side that won the match or round, which is not always the killer's
  (nothing after a draw);
- in the bottom one, the killer and the victim, in the colours we see them in,
  and between them the weapon, its attachments, and a headshot mark.

The middle of the replay stays clear. After the final kill the match report
opens at once ([modes.md](modes.md#match-flow)).

## Tests

- `rust/sim/src/killcam.rs`: timings, slow motion, the tape, and which
  kills earn a killcam.
- `godot/tests/killcam_test.gd`: a death without a killcam, then the final
  killcam, on a server; `-- --snd` plays the round-winning kill.
