"""The Anchor and its neighbour: two buildings under one party wall, on the
corner of Harbour Street and the dock.

East, the pub: limewashed brick, a green joinery front, a slate roof. West, the
ship chandler's: bare brick, its shop boarded up, the shell that hit its upper
floor still showing in the wall. Inside they are one route: the shop, a gap
knocked through the party wall, the bar.
"""

from __future__ import annotations

from . import anchor_rooms
from .kit import Block, chimney, pitched_roof, rubble
from .plan import ANCHOR, STREET, T, WALK, blocker, coping, cyl, deco, floor, roof, solid, tube

PARTY = -0.75  # the party wall's west face
CEILING = 3.4
GREEN, GOLD = "timber_painted_green", "paint_yellow"


def shopfront(face, a0, a1, bays, look, fascia, sign=None, sign_look="paint_cream", door=None, stall=0.62, top=2.75, glass="window_dark", boards=False, seed=0):
    """A joinery shopfront on a wall's face: stallriser, pilasters, panes over
    a deep sill, and a fascia with its cornice. `door` (a0, a1) stays clear."""
    span = (a1 - a0) / bays
    for i in range(bays + 1):
        a = a0 + span * i
        if door and door[0] - 0.05 < a < door[1] + 0.05:
            continue
        face.pilaster(a, 0.2, WALK, top, 0.14, look, cap=0.12, base=0.22)
    face.box(a0 - 0.18, a1 + 0.18, top, top + 0.5, -0.01, 0.13, fascia, detail=False)
    face.course(a0 - 0.26, a1 + 0.26, top + 0.5, 0.07, 0.3, look)
    face.course(a0 - 0.2, a1 + 0.2, top - 0.05, 0.05, 0.18, look)
    if sign:
        face.text(sign, (a0 + a1) / 2, top + 0.11, 0.132, 0.33, sign_look, depth=0.018)
    for i in range(bays):
        p0, p1 = a0 + span * i + 0.1, a0 + span * (i + 1) - 0.1
        if door and p0 < door[1] and p1 > door[0]:
            continue
        face.box(p0, p1, WALK, stall, -0.02, 0.05, look, detail=False)
        face.box(p0 + 0.12, p1 - 0.12, WALK + 0.12, stall - 0.1, 0.05, 0.075, look, bevel=0.012)
        face.box(p0 - 0.02, p1 + 0.02, stall, stall + 0.06, -0.02, 0.15, look, bevel=0.012)
        if boards:
            face.box(p0, p1, stall + 0.06, top - 0.05, -0.02, 0.012, "timber_tarred", detail=False)
            face.boards(p0 + 0.05, p1 - 0.05, stall + 0.12, top - 0.2, seed=seed + i, d=0.03)
            continue
        from .plan import K
        plane = face.plane + face.out * 0.02
        K.pane(p0, p1, stall + 0.06, top - 0.05, plane, face.axis, face.out, False, glass)
        n = max(2, round((p1 - p0) / 0.5))
        for j in range(1, n):
            a = p0 + (p1 - p0) * j / n
            face.box(a - 0.016, a + 0.016, stall + 0.06, top - 0.05, 0.0, 0.05, look)
        face.box(p0, p1, top - 0.62, top - 0.585, 0.0, 0.05, look)


def build():
    x0, x1, z0, z1 = ANCHOR
    chandler = Block(x0, PARTY, z0, z1, 8.0, "brick_warehouse", inner="brick_painted", inner_top=CEILING)
    pub = Block(PARTY, x1, z0, z1, 6.5, "brick_cream", inner="plaster_smoked", inner_top=CEILING)
    # The ways through: dock to shop, shop to bar, bar to street and yard.
    chandler.door("N", -3.8, -2.0)
    chandler.door("W", 15.0, 16.8)
    pub.door("S", 5.5, 7.3, frame=GREEN)
    pub.door("E", 13.0, 14.8, frame=GREEN)
    for block, side in ((chandler, "E"), (pub, "W")):
        block.walls[side].door(13.6, 16.4, 2.5, frame=False, y0=STREET)
    # The street front.
    s = chandler.face["S"]
    shopfront(s, -9.55, -1.2, 4, "timber_painted_navy", "timber_painted_navy", "MARLOW & SON  SHIP CHANDLERS", boards=True, seed=3)
    for a in (-8.6, -6.35):
        chandler.window("S", a, a + 1.05, 4.35, 6.2, frame="timber_painted_white", lintel="arch", panes=(2, 4))
    chandler.breach("S", -4.6, -2.0, 3.9, 6.6, seed=4)
    deco(-4.9, -1.7, 3.6, 7.0, z1 - 1.3, z1 - 1.25, "plaster_painted_light")  # the wrecked room behind it
    s.course(x0, PARTY, 3.62, 0.12, 0.05)
    s.course(x0 - 0.02, PARTY, 7.25, 0.1, 0.07)
    s.course(x0 - 0.02, PARTY, 7.35, 0.1, 0.12)
    s.quoins(x0, 1, 3.75, 7.25, seed=1)
    s.downpipe(PARTY - 0.18, WALK, 7.2)
    p = pub.face["S"]
    shopfront(p, 0.1, 9.55, 5, GREEN, GREEN, "THE ANCHOR", GOLD, door=(5.5, 7.3), glass="window_room")
    for a in (0.7, 3.0, 5.85, 8.1):
        pub.window("S", a, a + 1.0, 4.1, 5.7, pane="window_room" if a == 3.0 else "window_dark", frame="timber_painted_white", panes=(2, 4))
    p.gutter(PARTY + 0.05, x1 + 0.1, 6.5)
    p.quoins(x1, -1, 3.5, 6.45, seed=2)
    # Its board, swinging from an iron bracket over the door.
    for y in (4.3, 3.45):
        p.box(4.93, 4.98, y - 0.02, y + 0.02, 0.0, 1.35 if y > 4 else 0.1, "steel_painted_dark")
    p.tube([(4.955, 3.5, 0.02), (4.955, 3.85, 0.5), (4.955, 4.28, 1.2)], 0.014, "steel_painted_dark", sides=6)
    p.box(4.93, 4.98, 3.15, 4.2, 0.38, 1.26, GREEN, bevel=0.01)
    p.box(4.915, 4.995, 3.22, 4.13, 0.45, 1.19, "paint_navy")
    for w in (1, -1):
        a = 4.955 + w * 0.043
        q = lambda d, y: (a, y, d)  # noqa: E731 (an anchor in the board's plane)
        for pts, r in (([q(0.82, 3.36), q(0.82, 3.95)], 0.02), ([q(0.68, 3.82), q(0.96, 3.82)], 0.016),
                       ([q(0.58, 3.56), q(0.64, 3.42), q(0.82, 3.35), q(1.0, 3.42), q(1.06, 3.56)], 0.02),
                       ([q(0.82, 3.95), q(0.77, 4.0), q(0.82, 4.05), q(0.87, 4.0), q(0.82, 3.95)], 0.012)):
            p.tube(pts, r, "paint_cream", sides=6)
    # The dock side: plain, patched, with the kitchen's window and a door long shut.
    pub.opening("N", 1.0, 4.0, 0.95, 2.5)
    n = pub.face["N"]
    for a in (2.0, 6.4):
        pub.window("N", a, a + 0.95, 4.2, 5.6, frame="timber_painted_white", panes=(2, 4))
    n.gutter(PARTY + 0.05, x1 + 0.1, 6.5)
    n.downpipe(5.4, STREET, 6.4)
    n.boarded_door(7.4, 8.4, WALK, 2.2, look=GREEN)
    n.lintel(7.4, 8.4, 2.22)
    c = chandler.face["N"]
    c.text("CHANDLERY", -6.6, 5.0, 0.002, 0.62, "paint_cream", depth=0.003)
    c.text("ROPE  CHAIN  OILSKINS", -6.6, 4.5, 0.002, 0.26, "paint_cream", depth=0.003)
    chandler.window("N", -8.9, -7.9, 1.1, 2.5, frame="timber_painted_blue", lintel="arch")
    c.boards(-8.95, -7.85, 1.1, 2.5, seed=8, d=0.04)
    c.course(x0, PARTY, 3.62, 0.12, 0.05)
    c.course(x0, PARTY, 7.3, 0.12, 0.09)
    c.downpipe(-5.4, STREET, 7.2)
    chandler.window("N", -3.2, -2.2, 4.3, 6.0, frame="timber_painted_white", lintel="arch", panes=(2, 4))
    # The yards' sides.
    w = chandler.face["W"]
    for a in (12.0, 20.5):
        chandler.window("W", a, a + 1.0, 4.35, 6.1, frame="timber_painted_white", lintel="arch", panes=(2, 4))
    chandler.window("W", 19.6, 20.9, 1.1, 2.5, frame="timber_painted_blue", lintel="arch")
    w.course(z0, z1, 3.62, 0.12, 0.05)
    w.course(z0, z1, 7.3, 0.12, 0.09)
    w.quoins(z1, -1, 0.3, 7.25, seed=5)
    e = pub.face["E"]
    for a in (11.2, 17.4, 20.8):
        pub.window("E", a, a + 0.95, 4.1, 5.6, frame="timber_painted_white", panes=(2, 4))
    pub.window("E", 18.0, 19.6, 1.2, 2.4, pane="window_room", frame=GREEN, panes=(3, 2))
    e.downpipe(16.2, STREET, 6.2)
    e.quoins(z1, -1, 0.3, 6.45, seed=6)
    chandler.emit()
    pub.emit()
    # Roofs: slate over the pub, lead behind the chandler's parapet.
    pitched_roof(PARTY + 0.02, x1, z0, z1, 6.5, 9.9, "x", gable="brick_cream", verge=GREEN)
    chimney(x1 - 0.45, 15.0, 8.3, 11.0, look="brick_warehouse", pots=3)
    chimney(PARTY + 0.4, 19.5, 7.4, 10.4, look="brick_warehouse", pots=2)
    roof(x0 + T, PARTY - T, z0 + T, z1 - T, 7.4, False, look="roof_felt")
    coping(x0, PARTY, z0, z1, 8.0, False, look="sandstone_trim")
    deco(x0 + T, PARTY - T, 6.9, 7.4, z0 + T, z1 - T, "timber_tarred", faces=("y-",))
    # Inside: floors, a beamed ceiling, the party wall's opening propped with timber.
    floor(x0 + T, x1 - T, z0 + T, z1 - T, "floor_timber", "wood", False)
    for a0, a1 in ((x0 + T, PARTY - T), (PARTY + T, x1 - T)):
        roof(a0, a1, z0 + T, z1 - T, CEILING, False, look="floor_timber", ceiling="plaster_painted_light")
        k = round((z1 - z0) / 1.55)
        for i in range(1, k):
            z = z0 + (z1 - z0) * i / k
            deco(a0, a1, CEILING - 0.2, CEILING, z - 0.08, z + 0.08, "timber_tarred", bevel=0.012)
    for z in (13.52, 16.48):
        deco(PARTY - T - 0.02, PARTY + T + 0.02, WALK, 2.5, z - 0.1, z + 0.1, "timber_weathered", bevel=0.012)
    deco(PARTY - T - 0.04, PARTY + T + 0.04, 2.5, 2.78, 13.2, 16.8, "timber_weathered", bevel=0.015)
    bar()
    fireplace()
    anchor_rooms.build(pub, chandler)
    # What the shell brought down, on the pavement under the hole.
    rubble(-3.2, z1 + 0.75, 1.25, 0.4, seed=9, base=STREET)


def bar():
    """The counter, panelled, with a brass rail; the back bar on the wall behind it."""
    x0, x1, z0, z1 = 1.5, 6.5, 17.8, 18.6
    blocker(x0, x1, WALK, WALK + 1.1, z0, z1, surface="wood")
    deco(x0 + 0.06, x1 - 0.06, WALK, WALK + 1.02, z0 + 0.08, z1 - 0.1, GREEN)
    deco(x0 - 0.04, x1 + 0.04, WALK + 1.04, WALK + 1.1, z0 - 0.06, z1 + 0.02, "timber_tarred", bevel=0.015)
    deco(x0, x1, WALK, WALK + 0.12, z0 + 0.05, z0 + 0.09, "timber_tarred")
    for i in range(6):
        a0, a1 = x0 + 0.12 + i * 0.8, x0 + 0.12 + i * 0.8 + 0.72
        for b in ((a0, a1, 0.2, 0.26), (a0, a1, 0.9, 0.96), (a0, a0 + 0.06, 0.2, 0.96), (a1 - 0.06, a1, 0.2, 0.96)):
            deco(b[0], b[1], WALK + b[2], WALK + b[3], z0 + 0.055, z0 + 0.085, GREEN, detail=True)
    tube([(x0 + 0.1, WALK + 0.2, z0 - 0.12), (x1 - 0.1, WALK + 0.2, z0 - 0.12)], 0.022, "paint_yellow", sides=10)
    for i in range(5):
        x = x0 + 0.2 + i * 1.15
        tube([(x, WALK + 0.2, z0 - 0.12), (x, WALK + 0.2, z0 + 0.08)], 0.014, "paint_yellow", sides=6)
    # The back bar against the south wall: shelves between posts, a mirror behind.
    zb = 24.0 - T
    solid(0.6, 4.9, WALK, WALK + 0.9, zb - 0.5, zb, "timber_tarred", "wood")
    for y in (1.35, 1.75, 2.15):
        deco(0.7, 4.8, WALK + y, WALK + y + 0.03, zb - 0.28, zb, "timber_tarred")
    for x in (0.65, 2.05, 3.45, 4.85):
        deco(x - 0.04, x + 0.04, WALK + 0.9, WALK + 2.6, zb - 0.3, zb, "timber_tarred")
    deco(0.6, 4.9, WALK + 2.6, WALK + 2.75, zb - 0.36, zb, "timber_tarred", bevel=0.02)
    # Beer pumps on the counter.
    for x in (3.4, 3.62, 3.84):
        cyl(x, WALK + 1.1, WALK + 1.4, 18.3, 0.028, "paint_black", sides=10)
        tube([(x, WALK + 1.4, 18.3), (x, WALK + 1.62, 18.27)], 0.02, "paint_cream", sides=8)
        tube([(x, WALK + 1.36, 18.3), (x, WALK + 1.36, 18.15), (x, WALK + 1.28, 18.12)], 0.012, "steel_galv", sides=6)


def fireplace():
    """The pub's hearth on the north wall, under a chimney breast."""
    z = 10.0 + T
    solid(7.0, 9.2, WALK, CEILING, z, z + 0.35, "brick_warehouse")
    deco(7.45, 8.75, WALK, 1.2, z + 0.352, z + 0.36, "paint_black")
    for x in (7.3, 8.9):
        deco(x - 0.14, x + 0.14, WALK, 1.38, z + 0.35, z + 0.47, "sandstone_trim", bevel=0.012)
    deco(7.02, 9.18, 1.38, 1.5, z + 0.3, z + 0.6, "timber_tarred", bevel=0.015)
    deco(7.2, 9.0, STREET, WALK + 0.03, z + 0.35, z + 0.85, "kerb_stone", bevel=0.01)
