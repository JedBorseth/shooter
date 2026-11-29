//! Zombie pathing on Warehouse's real navigation mesh, zone by zone.
//!
//! `data/warehouse.navsoup` is Warehouse's Zombies layout baked as the
//! server bakes it at map load (`godot/tools/bake_zombie_nav.gd`): a 0.375 m
//! agent, 0.125 m by 0.1 m voxels, 1.8 m tall, 0.4 m climb, 40° slope, the
//! world and player-blocker layers, with every door shut. Its `# window`
//! and `# door` lines are where the horde links the mesh, its `# spawn`
//! lines the zombie spawns (zone, window), and its `# hound` lines the hound
//! spots (zone), which stand on the floor of every zone and serve here as
//! where players stand. Re-bake it when Warehouse's collision or Zombies
//! layout changes (docs/zombies.md, "The chase").

use std::collections::BTreeSet;
use std::time::Instant;

use shooter_sim::nav::follow::{self, MAX_EXPANSIONS_PER_TICK, MAX_SEARCHES_PER_TICK};
use shooter_sim::nav::mesh::flat;
use shooter_sim::nav::search::{MAX_EXPANSIONS, along};
use shooter_sim::nav::{
    Budget, Gate, Gates, Layout, LinkIds, NavMesh, NavSoup, Pathing, Searcher, Walker,
};
use shooter_sim::{TICK_DT, Vec3, rng};

const SOUP: &str = include_str!("data/warehouse.navsoup");

/// The start room's zone name here (the map's is "").
const OFFICE: &str = "office";

/// The rooms of the plan (`tools/warehouse_zombies_layout.py`): the five
/// zones, and the pockets outside windows players never reach: the
/// substation pad outside the start room, and the two trailers backed onto
/// the Stock Hall.
const REGIONS: [&str; 8] = [
    OFFICE,
    "production",
    "hall",
    "docks",
    "field",
    "pad",
    "trailer west",
    "trailer east",
];

/// The rooms each door joins, in the server's order.
const DOOR_JOINS: [(&str, &str); 6] = [
    (OFFICE, "production"),  // the office side shutter
    (OFFICE, "hall"),        // the dispatch shutter
    ("production", "hall"),  // the line gate, which names both
    ("hall", "docks"),       // the dock ramp
    ("production", "field"), // the north gate
    ("production", "field"), // the truck breach
];

/// Where each window's zombies come from, and the room they climb into.
fn window_joins(window: usize) -> (&'static str, &'static str) {
    match window {
        0..=3 => ("pad", OFFICE),
        4 | 5 => ("field", "production"),
        6 => ("docks", "hall"),
        7 => ("trailer west", "hall"),
        _ => ("trailer east", "hall"),
    }
}

struct Spawn {
    at: Vec3,
    zone: String,
    window: Option<usize>,
}

struct Warehouse {
    mesh: NavMesh,
    links: LinkIds,
    spawns: Vec<Spawn>,
    /// The hound spots: (feet, zone).
    spots: Vec<(Vec3, String)>,
    /// The doors' zones, in the server's order (`# door` lines carry no
    /// zones; they follow the plan).
    door_zones: Vec<Vec<&'static str>>,
}

fn zone_name(word: &str) -> String {
    if word == "-" { OFFICE } else { word }.to_owned()
}

fn warehouse() -> Warehouse {
    let soup = NavSoup::parse(SOUP).expect("the fixture parses");
    let layout = Layout::parse(SOUP).expect("its layout parses");
    assert_eq!(layout.windows.len(), 9, "nine windows");
    assert_eq!(layout.doors.len(), 6, "six doors");
    let mut mesh = NavMesh::build(&soup);
    let links = layout.link(&mut mesh);
    let words = |prefix: &str| -> Vec<Vec<String>> {
        SOUP.lines()
            .filter_map(|l| l.strip_prefix(prefix))
            .map(|l| l.split_whitespace().map(str::to_owned).collect())
            .collect()
    };
    let point = |w: &[String]| {
        Vec3::new(
            w[0].parse().unwrap(),
            w[1].parse().unwrap(),
            w[2].parse().unwrap(),
        )
    };
    let spawns = words("# spawn ")
        .iter()
        .map(|w| Spawn {
            at: point(w),
            zone: zone_name(&w[3]),
            window: w[4].parse().ok(),
        })
        .collect();
    let spots = words("# hound ")
        .iter()
        .map(|w| (point(w), zone_name(&w[3])))
        .collect();
    let door_zones = vec![
        vec!["production"],
        vec!["hall"],
        vec!["production", "hall"],
        vec!["docks"],
        vec!["field"],
        vec!["field"],
    ];
    Warehouse {
        mesh,
        links,
        spawns,
        spots,
        door_zones,
    }
}

impl Warehouse {
    fn island(&self, at: Vec3) -> u32 {
        let (poly, _) = self
            .mesh
            .snap(at, follow::SNAP_REACH)
            .unwrap_or_else(|| panic!("{at} is off the mesh"));
        self.mesh.polys[poly as usize].island
    }

    /// The room a spawn's zombie starts in.
    fn spawn_region(&self, spawn: &Spawn) -> &'static str {
        match spawn.window {
            Some(w) => window_joins(w).0,
            None => region(&spawn.zone),
        }
    }

    /// One player spot in each zone: the first hound spot there.
    fn players(&self) -> Vec<(Vec3, &'static str)> {
        REGIONS[..5]
            .iter()
            .map(|&r| {
                let at = self.spots.iter().find(|(_, z)| z == r).expect(r).0;
                (at, r)
            })
            .collect()
    }

    /// Gates with every window bare and the doors in `open` (a bit each).
    fn gates(&self, open: u32) -> Gates {
        let mut gates = Gates::default();
        for w in 0..self.links.windows.len() {
            gates.set_window(w, true);
        }
        for d in 0..self.links.doors.len() {
            gates.set_door(d, open & (1 << d) != 0);
        }
        gates
    }

    /// The zones players may stand in with the doors in `open` bought.
    fn open_zones(&self, open: u32) -> BTreeSet<&'static str> {
        let mut zones = BTreeSet::from([OFFICE]);
        for (d, z) in self.door_zones.iter().enumerate() {
            if open & (1 << d) != 0 {
                zones.extend(z.iter().copied());
            }
        }
        zones
    }
}

fn region(zone: &str) -> &'static str {
    REGIONS.iter().copied().find(|r| *r == zone).expect(zone)
}

/// The rooms a zombie starting in `from` can walk to, by the plan, with
/// the doors in `open` bought and every window bare.
fn reachable(from: &'static str, open: u32) -> BTreeSet<&'static str> {
    let mut seen = BTreeSet::from([from]);
    loop {
        let before = seen.len();
        for (d, (a, b)) in DOOR_JOINS.iter().enumerate() {
            if open & (1 << d) != 0 {
                if seen.contains(a) {
                    seen.insert(b);
                }
                if seen.contains(b) {
                    seen.insert(a);
                }
            }
        }
        for w in 0..9 {
            let (outside, inside) = window_joins(w);
            if seen.contains(outside) {
                seen.insert(inside);
            }
        }
        if seen.len() == before {
            return seen;
        }
    }
}

/// Moves `at` to `to` if that stays on the mesh, else to the nearest
/// point of the mesh to `to`; across a link, straight on.
fn slide(mesh: &NavMesh, at: Vec3, to: Vec3, on_link: bool) -> Vec3 {
    // The mesh stands 0.375 m off the walls and a zombie is 0.3 m round,
    // so its body may hang this far past the mesh's edge before it touches.
    if let Some((_, on)) = mesh.snap(to, 0.075) {
        return Vec3::new(to.x, on.y, to.z);
    }
    if on_link {
        return to;
    }
    // Against the edge of the mesh: slide along it (to the nearest point
    // on it), as the body slides along the wall the edge stands off.
    mesh.snap(to, 0.3).map_or(at, |(_, on)| on)
}

#[test]
fn the_bake_parts_the_zones_and_links_them() {
    let w = warehouse();
    assert!(w.mesh.polys.len() > 1500, "{} polygons", w.mesh.polys.len());
    assert!(
        w.links
            .windows
            .iter()
            .chain(&w.links.doors)
            .all(Option::is_some),
        "every window and door has its link: {:?}",
        w.links
    );
    // With every door shut, each room is its own piece of mesh.
    let islands: Vec<u32> = REGIONS
        .iter()
        .map(|&r| {
            let on: BTreeSet<u32> = w
                .spots
                .iter()
                .filter(|(_, z)| z == r)
                .map(|(at, _)| w.island(*at))
                .chain(
                    w.spawns
                        .iter()
                        .filter(|s| w.spawn_region(s) == r)
                        .map(|s| w.island(s.at)),
                )
                .collect();
            assert_eq!(on.len(), 1, "{r} stands on one piece: {on:?}");
            on.into_iter().next().unwrap()
        })
        .collect();
    let distinct: BTreeSet<u32> = islands.iter().copied().collect();
    assert_eq!(distinct.len(), REGIONS.len(), "{islands:?}");
    let island_of = |r: &str| islands[REGIONS.iter().position(|x| *x == r).unwrap()];
    for (d, link) in w.links.doors.iter().enumerate() {
        let l = w.mesh.links[link.unwrap() as usize];
        let (a, b) = DOOR_JOINS[d];
        let ends = BTreeSet::from([
            w.mesh.polys[l.from as usize].island,
            w.mesh.polys[l.to as usize].island,
        ]);
        assert_eq!(
            ends,
            BTreeSet::from([island_of(a), island_of(b)]),
            "door {d}"
        );
        assert!(l.two_way);
        assert_eq!(l.gate, Gate::Door(d as u16));
    }
    for (i, link) in w.links.windows.iter().enumerate() {
        let l = w.mesh.links[link.unwrap() as usize];
        let (outside, inside) = window_joins(i);
        assert_eq!(
            w.mesh.polys[l.from as usize].island,
            island_of(outside),
            "window {i}"
        );
        assert_eq!(
            w.mesh.polys[l.to as usize].island,
            island_of(inside),
            "window {i}"
        );
        assert!(!l.two_way);
    }
}

/// Every combination of bought doors: each spawn in an open zone reaches a
/// player in each open zone exactly when the plan says a way is open, and
/// otherwise its route stops short, never through a shut door.
#[test]
fn every_spawn_reaches_every_open_zone_and_no_shut_door_lets_one_through() {
    let w = warehouse();
    let mut searcher = Searcher::new();
    let mut worst = 0;
    let mut searches = 0;
    for open in 0..(1u32 << 6) {
        let gates = w.gates(open);
        let zones = w.open_zones(open);
        for spawn in w.spawns.iter().filter(|s| zones.contains(region(&s.zone))) {
            let from = w.spawn_region(spawn);
            let expect = reachable(from, open);
            let start = w.mesh.snap(spawn.at, follow::SNAP_REACH).unwrap();
            for (player, zone) in w.players().into_iter().filter(|(_, z)| zones.contains(z)) {
                let route = searcher.find(
                    &w.mesh,
                    &gates,
                    start.1,
                    start.0,
                    player,
                    w.mesh.locate(player),
                    MAX_EXPANSIONS,
                );
                searches += 1;
                worst = worst.max(route.expanded);
                assert_eq!(
                    route.partial,
                    !expect.contains(zone),
                    "doors {open:06b}: from {} ({from}) to {zone}",
                    spawn.at
                );
                for corner in &route.corners {
                    if let Some(link) = corner.link {
                        assert!(
                            gates.passable(w.mesh.links[link as usize].gate),
                            "shut link"
                        );
                    }
                }
            }
        }
    }
    println!("{searches} searches, the worst expanded {worst}");
    assert!(worst < MAX_EXPANSIONS, "worst search expanded {worst}");
}

#[test]
fn the_same_search_gives_the_same_path() {
    let w = warehouse();
    let gates = w.gates(0b11_1111);
    let (from, to) = (w.spawns[0].at, w.players()[3].0);
    let start = w.mesh.locate(from).unwrap();
    let find = |s: &mut Searcher| {
        s.find(
            &w.mesh,
            &gates,
            from,
            start,
            to,
            w.mesh.locate(to),
            MAX_EXPANSIONS,
        )
    };
    let first = find(&mut Searcher::new());
    assert!(!first.partial);
    let mut reused = Searcher::new();
    for spawn in &w.spawns[1..5] {
        // A searcher that has run other searches in between gives the same.
        reused.find(
            &w.mesh,
            &gates,
            spawn.at,
            w.mesh.locate(spawn.at).unwrap(),
            to,
            w.mesh.locate(to),
            MAX_EXPANSIONS,
        );
        assert_eq!(find(&mut reused), first);
    }
}

/// What [`chase`] found.
struct Chase {
    /// Seconds each walker took to get in reach (`None`: never).
    reached: Vec<Option<f32>>,
    /// Every island each walker stood on.
    visited: Vec<BTreeSet<u32>>,
    /// Where each ended.
    ends: Vec<Vec3>,
    worst_tick: u32,
    mean_tick: f64,
}

/// One walker per start, after `players` (standing still), walking the
/// mesh at `speed` with the horde's walker and per-tick budget, with the
/// doors in `open` bought and every window bare.
fn chase(
    w: &Warehouse,
    starts: &[Vec3],
    players: &[Vec3],
    rules: follow::FollowRules,
    speed: f32,
    open: u32,
    seconds: f32,
) -> Chase {
    let gates = w.gates(open);
    let mut searcher = Searcher::new();
    let mut walkers: Vec<(Vec3, Walker)> = starts
        .iter()
        .enumerate()
        .map(|(i, &p)| (p, Walker::new(rng::hash(i as u32, 77), rules, speed, 0.3)))
        .collect();
    let mut out = Chase {
        reached: vec![None; starts.len()],
        visited: starts
            .iter()
            .map(|&s| BTreeSet::from([w.island(s)]))
            .collect(),
        worst_tick: 0,
        mean_tick: 0.0,
        ends: Vec::new(),
    };
    let ticks = (seconds / TICK_DT) as u32;
    let began = Instant::now();
    for tick in 0..ticks {
        let mut budget = Budget::per_tick();
        let claims: Vec<Vec3> = walkers
            .iter()
            .filter_map(|w| w.1.follower.claim())
            .collect();
        let crowd: Vec<Vec3> = walkers.iter().map(|w| w.0).collect();
        let mut pathing = Pathing {
            mesh: &w.mesh,
            gates: &gates,
            claimed: &claims,
            crowd: &crowd,
            searcher: &mut searcher,
            budget: &mut budget,
            clock: tick as f32 * TICK_DT,
        };
        for (i, (at, walker)) in walkers.iter_mut().enumerate() {
            if out.reached[i].is_some() {
                continue;
            }
            let target = *players
                .iter()
                .min_by(|a, b| a.distance(*at).total_cmp(&b.distance(*at)))
                .unwrap();
            if flat(*at).distance(flat(target)) < 1.3 && (at.y - target.y).abs() < 1.0 {
                out.reached[i] = Some(tick as f32 * TICK_DT);
                continue;
            }
            let (velocity, steer) = walker.velocity(&mut pathing, *at, target);
            let before = *at;
            *at = slide(&w.mesh, *at, *at + velocity * TICK_DT, steer.link.is_some());
            walker.moved(velocity, (*at - before) / TICK_DT, TICK_DT);
            if let Some((poly, _)) = w.mesh.snap(*at, 0.1) {
                out.visited[i].insert(w.mesh.polys[poly as usize].island);
            }
        }
        let spent = MAX_EXPANSIONS_PER_TICK - budget.expansions;
        assert!(budget.searches <= MAX_SEARCHES_PER_TICK);
        out.worst_tick = out.worst_tick.max(spent);
    }
    out.mean_tick = began.elapsed().as_secs_f64() / f64::from(ticks);
    out.ends = walkers.iter().map(|w| w.0).collect();
    out
}

#[test]
fn with_every_door_open_zombies_from_every_spawn_reach_a_player_in_every_zone() {
    let w = warehouse();
    let starts: Vec<Vec3> = w.spawns.iter().map(|s| s.at).collect();
    for (player, zone) in w.players() {
        let run = chase(&w, &starts, &[player], follow::ZOMBIE, 2.8, 0b11_1111, 75.0);
        for (i, reached) in run.reached.iter().enumerate() {
            assert!(
                reached.is_some(),
                "the zombie from {} never reached {zone}: it ended at {}",
                starts[i],
                run.ends[i]
            );
        }
        let slowest = run.reached.iter().flatten().fold(0.0f32, |a, &b| a.max(b));
        println!(
            "zombies to {zone}: all in by {slowest:.1} s, worst tick {} expansions, {:.1} us a tick",
            run.worst_tick,
            run.mean_tick * 1e6
        );
    }
    let players: Vec<Vec3> = w.players().iter().map(|p| p.0).collect();
    let run = chase(&w, &starts, &players, follow::HOUND, 6.2, 0b11_1111, 30.0);
    assert!(
        run.reached.iter().all(Option::is_some),
        "hounds: {:?}",
        run.reached
    );
    // The Big Cat spawns at hound spots inside open zones and walks the
    // mesh with its wider clearance rules across every zone.
    for (player, zone) in w.players() {
        let run = chase(
            &w,
            &players,
            &[player],
            follow::BIG_CAT,
            5.0,
            0b11_1111,
            60.0,
        );
        for (i, reached) in run.reached.iter().enumerate() {
            assert!(
                reached.is_some(),
                "The Big Cat from {} never reached {zone}: ended at {}",
                players[i],
                run.ends[i]
            );
        }
    }
}

/// The start room with only the office side shutter bought: zombies from
/// the docks (the Stock Hall's windows) come in to the hall and stop
/// there, and none sets foot in the office or Production; zombies from the
/// pad come in through the office windows.
#[test]
fn zombies_never_walk_through_a_shut_door() {
    let w = warehouse();
    let open = 0b00_0001;
    let player = w.players()[0].0;
    let starts: Vec<Vec3> = w
        .spawns
        .iter()
        .filter(|s| s.window.is_some())
        .map(|s| s.at)
        .collect();
    let run = chase(&w, &starts, &[player], follow::ZOMBIE, 2.8, open, 40.0);
    let office = w.island(player);
    let production = w.island(w.players()[1].0);
    for (i, spawn) in w.spawns.iter().filter(|s| s.window.is_some()).enumerate() {
        let from = w.spawn_region(spawn);
        let ok = reachable(from, open).contains(OFFICE);
        assert_eq!(run.reached[i].is_some(), ok, "from {from} at {}", spawn.at);
        if !ok {
            assert!(
                !run.visited[i].contains(&office) && !run.visited[i].contains(&production),
                "the zombie from {} got past a shut door",
                spawn.at
            );
        }
    }
}

/// The budget the horde is held to: 24 zombies and 8 hounds chasing four
/// players who keep moving round the open zones, for a minute of server
/// ticks. The searches a tick are capped by construction; this checks the
/// cap leaves no walker without a path for long and measures the cost.
#[test]
fn a_full_horde_stays_inside_the_tick_budget() {
    let w = warehouse();
    let open = 0b11_1111;
    let gates = w.gates(open);
    let mut searcher = Searcher::new();
    let stands: Vec<Vec3> = w.spots.iter().map(|s| s.0).collect();
    let mut walkers: Vec<(Vec3, Walker, bool)> = (0..33)
        .map(|i| {
            if i == 32 {
                (
                    stands[0],
                    Walker::new(rng::hash(i as u32, 5), follow::BIG_CAT, 6.6, 0.7),
                    false,
                )
            } else {
                let hound = i >= 24;
                let (start, rules, speed) = if hound {
                    (stands[i % stands.len()], follow::HOUND, 6.2)
                } else {
                    (w.spawns[i % w.spawns.len()].at, follow::ZOMBIE, 2.8)
                };
                (
                    start,
                    Walker::new(rng::hash(i as u32, 5), rules, speed, 0.3),
                    hound,
                )
            }
        })
        .collect();
    let ticks = (60.0 / TICK_DT) as u32;
    let mut legs: Vec<(Vec3, Vec<shooter_sim::nav::Corner>)> = vec![(Vec3::ZERO, Vec::new()); 4];
    let mut expansions = 0u64;
    let mut searches = 0u64;
    let mut worst_tick = 0u32;
    let mut slowest = 0.0f64;
    let began = Instant::now();
    for tick in 0..ticks {
        // The players walk the mesh between the zones at 5 m/s, a new leg
        // every 6 s.
        if tick % 720 == 0 {
            for (k, leg) in legs.iter_mut().enumerate() {
                let n = tick as usize / 720 + k * 3;
                let from = stands[n % stands.len()];
                let to = stands[(n + 5) % stands.len()];
                let route = searcher.find(
                    &w.mesh,
                    &gates,
                    from,
                    w.mesh.locate(from).unwrap(),
                    to,
                    w.mesh.locate(to),
                    MAX_EXPANSIONS,
                );
                *leg = (from, route.corners);
            }
        }
        let players: Vec<Vec3> = legs
            .iter()
            .map(|(from, corners)| along(*from, corners, 5.0 * (tick % 720) as f32 * TICK_DT))
            .collect();
        let tick_began = Instant::now();
        let mut budget = Budget::per_tick();
        let claims: Vec<Vec3> = walkers
            .iter()
            .filter_map(|w| w.1.follower.claim())
            .collect();
        let crowd: Vec<Vec3> = walkers.iter().map(|w| w.0).collect();
        let mut pathing = Pathing {
            mesh: &w.mesh,
            gates: &gates,
            claimed: &claims,
            crowd: &crowd,
            searcher: &mut searcher,
            budget: &mut budget,
            clock: tick as f32 * TICK_DT,
        };
        // Rotate who goes first, so no walker always finds the budget spent.
        let n = walkers.len();
        for k in 0..n {
            let (at, walker, _) = &mut walkers[(k + tick as usize) % n];
            let before = walker.follower.repaths();
            let target = *players
                .iter()
                .min_by(|a, b| a.distance(*at).total_cmp(&b.distance(*at)))
                .unwrap();
            let (velocity, steer) = walker.velocity(&mut pathing, *at, target);
            searches += u64::from(walker.follower.repaths() - before);
            // Stand and swing once in reach.
            if flat(*at).distance(flat(target)) > 1.3 {
                *at = slide(&w.mesh, *at, *at + velocity * TICK_DT, steer.link.is_some());
            }
        }
        let spent = MAX_EXPANSIONS_PER_TICK - budget.expansions;
        expansions += u64::from(spent);
        worst_tick = worst_tick.max(spent);
        slowest = slowest.max(tick_began.elapsed().as_secs_f64());
    }
    let mean = began.elapsed().as_secs_f64() / f64::from(ticks);
    let per_second = searches as f64 / 60.0;
    println!(
        "horde of 33 (24 zombies, 8 hounds, 1 Big Cat): {per_second:.0} paths a second, \
         {:.0} expansions a tick on average, worst tick {worst_tick}, {:.1} us a tick on average, \
         slowest {:.0} us",
        expansions as f64 / f64::from(ticks),
        mean * 1e6,
        slowest * 1e6
    );
    // Black Ops' cadence is about 1.3 paths a second a zombie (every 0.5
    // to 1 s) and 5 a hound, plus one every think (20 Hz) near a moving
    // player with the way blocked; those are a handful of polygons each.
    // What costs is expansions: hold the average to a few hundred a tick.
    assert!(per_second < 400.0, "{per_second} a second");
    assert!(
        expansions / u64::from(ticks) < 400,
        "{} a tick",
        expansions / u64::from(ticks)
    );
    assert!(worst_tick <= MAX_EXPANSIONS_PER_TICK);
    // A server tick is 8.3 ms. Even an unoptimised test build spends a
    // small share of it here.
    assert!(mean < 0.002, "{:.0} us a tick", mean * 1e6);
}
