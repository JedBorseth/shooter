//! Zombie pathing on Warehouse's real navigation mesh.
//!
//! `data/warehouse.navsoup` is Warehouse's collision (the map as it was cut
//! in #422, before Zombies came back to it) baked with the bots' settings:
//! a 0.375 m agent, 0.125 m by 0.1 m voxels, 1.8 m tall, 0.4 m climb, 40°
//! slope, world and blocker layers. Its `# point` lines are the map's
//! multiplayer spawns, which cover every part of the floor. Re-bake it
//! when Warehouse's collision changes (docs/zombies.md, "Pathing").

use std::time::Instant;

use shooter_sim::nav::follow::{self, Context, MAX_EXPANSIONS_PER_TICK, MAX_SEARCHES_PER_TICK};
use shooter_sim::nav::mesh::flat;
use shooter_sim::nav::search::{MAX_EXPANSIONS, along};
use shooter_sim::nav::{Budget, Follower, Gates, NavMesh, NavSoup, Searcher};
use shooter_sim::{TICK_DT, Vec3, rng};

/// Moves `at` to `to` if that stays on the mesh, else to the nearest
/// point of the mesh to `to`.
fn slide(mesh: &NavMesh, at: Vec3, to: Vec3) -> Vec3 {
    // The mesh stands 0.375 m off the walls and a zombie is 0.3 m round,
    // so its body may hang this far past the mesh's edge before it touches.
    if let Some((_, on)) = mesh.snap(to, 0.075) {
        return Vec3::new(to.x, on.y, to.z);
    }
    // Against the edge of the mesh: slide along it (to the nearest point
    // on it), as the body slides along the wall the edge stands off.
    mesh.snap(to, 0.3).map_or(at, |(_, on)| on)
}

const SOUP: &str = include_str!("data/warehouse.navsoup");

fn warehouse() -> (NavMesh, Vec<Vec3>) {
    let soup = NavSoup::parse(SOUP).expect("the fixture parses");
    let points = SOUP
        .lines()
        .filter_map(|l| l.strip_prefix("# point "))
        .map(|l| {
            let c: Vec<f32> = l.split_whitespace().map(|w| w.parse().unwrap()).collect();
            Vec3::new(c[0], c[1], c[2])
        })
        .collect();
    (NavMesh::build(&soup), points)
}

/// The spawns on the floor's main piece of mesh, snapped onto it.
fn floor_spawns(mesh: &NavMesh, points: &[Vec3]) -> Vec<Vec3> {
    let snapped: Vec<(u32, Vec3)> = points
        .iter()
        .filter_map(|&p| mesh.snap(p, follow::SNAP_REACH))
        .collect();
    let mut counts = vec![0; mesh.islands() as usize];
    for &(poly, _) in &snapped {
        counts[mesh.polys[poly as usize].island as usize] += 1;
    }
    let main = (0..counts.len()).max_by_key(|&i| counts[i]).unwrap() as u32;
    snapped
        .into_iter()
        .filter(|&(poly, _)| mesh.polys[poly as usize].island == main)
        .map(|(_, p)| p)
        .collect()
}

#[test]
fn the_bake_welds_into_one_floor() {
    let (mesh, points) = warehouse();
    assert!(mesh.polys.len() > 1500, "{} polygons", mesh.polys.len());
    let floor = floor_spawns(&mesh, &points);
    // Every multiplayer spawn stands on the one connected floor.
    assert_eq!(
        floor.len(),
        points.len(),
        "{} of {} spawns",
        floor.len(),
        points.len()
    );
}

#[test]
fn every_spawn_reaches_every_other() {
    let (mesh, points) = warehouse();
    let floor = floor_spawns(&mesh, &points);
    let gates = Gates::default();
    let mut searcher = Searcher::new();
    let mut worst = 0;
    for &from in &floor {
        let start = mesh.locate(from).unwrap();
        for &to in &floor {
            let route = searcher.find(
                &mesh,
                &gates,
                from,
                start,
                to,
                mesh.locate(to),
                MAX_EXPANSIONS,
            );
            assert!(!route.partial, "{from} to {to}");
            assert!(route.length_from(from) >= from.distance(to) - 1e-3);
            worst = worst.max(route.expanded);
        }
    }
    assert!(worst < MAX_EXPANSIONS / 2, "worst search expanded {worst}");
}

#[test]
fn the_same_search_gives_the_same_path() {
    let (mesh, points) = warehouse();
    let floor = floor_spawns(&mesh, &points);
    let gates = Gates::default();
    let (from, to) = (floor[0], floor[floor.len() / 2]);
    let start = mesh.locate(from).unwrap();
    let first = Searcher::new().find(
        &mesh,
        &gates,
        from,
        start,
        to,
        mesh.locate(to),
        MAX_EXPANSIONS,
    );
    let mut reused = Searcher::new();
    for k in 0..4 {
        // A searcher that has run other searches in between gives the same.
        let other = floor[k + 1];
        reused.find(
            &mesh,
            &gates,
            other,
            mesh.locate(other).unwrap(),
            to,
            mesh.locate(to),
            MAX_EXPANSIONS,
        );
        let again = reused.find(
            &mesh,
            &gates,
            from,
            start,
            to,
            mesh.locate(to),
            MAX_EXPANSIONS,
        );
        assert_eq!(again, first);
    }
}

/// One walker per spawn, all after `players` (standing still): every one
/// must get within reach of the nearest, walking the mesh at a run, with
/// the horde's per-tick budget. Returns the most expansions any tick took
/// and the mean time per tick.
fn chase(
    mesh: &NavMesh,
    starts: &[Vec3],
    players: &[Vec3],
    rules: &follow::FollowRules,
    speed: f32,
    seconds: f32,
) -> (u32, f64) {
    let gates = Gates::default();
    let mut searcher = Searcher::new();
    let mut walkers: Vec<(Vec3, Follower, Option<f32>)> = starts
        .iter()
        .enumerate()
        .map(|(i, &p)| (p, Follower::new(rng::hash(i as u32, 77)), None))
        .collect();
    let ticks = (seconds / TICK_DT) as u32;
    let mut worst = 0;
    let began = Instant::now();
    for tick in 0..ticks {
        let clock = tick as f32 * TICK_DT;
        let mut budget = Budget::per_tick();
        let claims: Vec<Vec3> = walkers.iter().filter_map(|w| w.1.claim()).collect();
        let context = Context {
            mesh,
            gates: &gates,
            claimed: &claims,
        };
        for (at, follower, reached) in &mut walkers {
            if reached.is_some() {
                continue;
            }
            let target = *players
                .iter()
                .min_by(|a, b| a.distance(*at).total_cmp(&b.distance(*at)))
                .unwrap();
            if flat(*at).distance(flat(target)) < 1.3 {
                *reached = Some(clock);
                continue;
            }
            let steer = follower.steer(
                &context,
                &mut searcher,
                &mut budget,
                rules,
                *at,
                target,
                clock,
            );
            let to = Vec3::new(steer.toward.x - at.x, 0.0, steer.toward.z - at.z);
            let len = to.length();
            let before = *at;
            if len > 1e-6 {
                *at = slide(mesh, *at, *at + to / len * (speed * TICK_DT).min(len));
            }
            let moved = flat(*at).distance(flat(before)) / TICK_DT;
            follower.moved(rules, speed, moved, TICK_DT);
        }
        let spent = MAX_EXPANSIONS_PER_TICK - budget.expansions;
        assert!(budget.searches <= MAX_SEARCHES_PER_TICK);
        worst = worst.max(spent);
    }
    let mean = began.elapsed().as_secs_f64() / ticks as f64;
    for (i, (at, _, reached)) in walkers.iter().enumerate() {
        assert!(
            reached.is_some(),
            "walker {i} from {} stuck at {at}",
            starts[i]
        );
    }
    (worst, mean)
}

#[test]
fn zombies_from_every_spawn_reach_players_in_every_corner() {
    let (mesh, points) = warehouse();
    let floor = floor_spawns(&mesh, &points);
    // Four players at the spawns farthest apart: north, south, east, west.
    let by = |key: fn(&Vec3) -> f32, max: bool| {
        let pick = floor.iter().copied().max_by(|a, b| {
            let (ka, kb) = (key(a), key(b));
            if max {
                ka.total_cmp(&kb)
            } else {
                kb.total_cmp(&ka)
            }
        });
        pick.unwrap()
    };
    let players = [
        by(|p| p.z, true),
        by(|p| p.z, false),
        by(|p| p.x, true),
        by(|p| p.x, false),
    ];
    for player in players {
        // Every spawn's zombie goes for this one player.
        let (worst, mean) = chase(&mesh, &floor, &[player], &follow::ZOMBIE, 2.8, 45.0);
        assert!(worst <= MAX_EXPANSIONS_PER_TICK);
        println!(
            "zombies to {player}: worst tick {worst} expansions, {:.1} us a tick",
            mean * 1e6
        );
    }
    let (_, mean) = chase(&mesh, &floor, &players, &follow::HOUND, 6.2, 30.0);
    println!("hounds: {:.1} us a tick", mean * 1e6);
}

/// The budget the horde is held to: 24 zombies and 8 hounds chasing four
/// players who keep moving, for a minute of server ticks. The searches a
/// tick are capped by construction; this checks the cap leaves no walker
/// without a path for long and measures the cost.
#[test]
fn a_full_horde_stays_inside_the_tick_budget() {
    let (mesh, points) = warehouse();
    let floor = floor_spawns(&mesh, &points);
    let gates = Gates::default();
    let mut searcher = Searcher::new();
    let mut walkers: Vec<(Vec3, Follower, bool)> = (0..32)
        .map(|i| {
            let start = floor[(i * 7) % floor.len()];
            (start, Follower::new(rng::hash(i as u32, 5)), i >= 24)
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
        let clock = tick as f32 * TICK_DT;
        // The players walk the mesh from spawn to spawn at 5 m/s, a new
        // leg every 6 s.
        if tick % 720 == 0 {
            for (k, leg) in legs.iter_mut().enumerate() {
                let n = tick as usize / 720 + k * 9;
                let from = floor[n % floor.len()];
                let to = floor[(n + 5) % floor.len()];
                let route = searcher.find(
                    &mesh,
                    &gates,
                    from,
                    mesh.locate(from).unwrap(),
                    to,
                    mesh.locate(to),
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
        let claims: Vec<Vec3> = walkers.iter().filter_map(|w| w.1.claim()).collect();
        let context = Context {
            mesh: &mesh,
            gates: &gates,
            claimed: &claims,
        };
        // Rotate who goes first, as the horde does, so no walker always
        // finds the budget spent.
        let n = walkers.len();
        for k in 0..n {
            let (at, follower, hound) = &mut walkers[(k + tick as usize) % n];
            let before = follower.repaths();
            let target = *players
                .iter()
                .min_by(|a, b| a.distance(*at).total_cmp(&b.distance(*at)))
                .unwrap();
            let (rules, speed) = if *hound {
                (&follow::HOUND, 6.2)
            } else {
                (&follow::ZOMBIE, 2.8)
            };
            let steer = follower.steer(
                &context,
                &mut searcher,
                &mut budget,
                rules,
                *at,
                target,
                clock,
            );
            searches += u64::from(follower.repaths() - before);
            let to = Vec3::new(steer.toward.x - at.x, 0.0, steer.toward.z - at.z);
            let len = to.length();
            // Stand and swing once in reach.
            if flat(*at).distance(flat(target)) > 1.3 && len > 1e-6 {
                *at = slide(&mesh, *at, *at + to / len * (speed * TICK_DT).min(len));
            }
        }
        let spent = MAX_EXPANSIONS_PER_TICK - budget.expansions;
        expansions += u64::from(spent);
        worst_tick = worst_tick.max(spent);
        slowest = slowest.max(tick_began.elapsed().as_secs_f64());
    }
    let mean = began.elapsed().as_secs_f64() / ticks as f64;
    let per_second = searches as f64 / 60.0;
    println!(
        "horde of 32: {per_second:.0} paths a second, {:.0} expansions a tick on average, \
         worst tick {worst_tick}, {:.1} us a tick on average, slowest {:.0} us",
        expansions as f64 / ticks as f64,
        mean * 1e6,
        slowest * 1e6
    );
    // Black Ops' cadence is about 1.3 paths a second a zombie (every 0.5
    // to 1 s) and 5 a hound, plus one every think (20 Hz) near a moving
    // player with the way blocked; those are a handful of polygons each.
    // What costs is expansions: hold the average to a few hundred a tick.
    assert!(per_second < 400.0, "{per_second} a second");
    assert!(
        expansions / u64::from(ticks) < 300,
        "{} a tick",
        expansions / u64::from(ticks)
    );
    assert!(worst_tick <= MAX_EXPANSIONS_PER_TICK);
    // A server tick is 8.3 ms. Even an unoptimised test build spends a
    // small share of it here.
    assert!(mean < 0.002, "{:.0} us a tick", mean * 1e6);
}
