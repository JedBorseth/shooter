//! Links for a Zombies map's windows and debris, placed from where the map
//! puts them.
//!
//! The bake leaves both shut: a window's player blocker cuts the mesh
//! there, and the server bakes with the debris in place. So the rooms on
//! either side are separate pieces, and only a link joins them:
//!
//! - A window is one way, from the outside to in: zombies come in through
//!   windows and never go back out (Black Ops' `zombie_goto_entrance`, then
//!   the climb in). It opens once every board is off.
//! - Debris is two way, and opens once a player buys it.

use glam::Vec3;

use super::mesh::{Gate, NavMesh, flat};

/// A link's ends stand this far (metres) out from the window or debris on
/// each side, past the mesh's margin round the wall.
pub const STANDOFF: f32 = 0.8;
/// And snap to the mesh from this far away.
pub const REACH: f32 = 1.5;

/// Adds window `index`'s link: from outside the barrier at `barrier` (the
/// side `outside` is on, such as its zombie spawn) to `inside` (the
/// window's far side, when the map marks one) or straight through. `None`
/// when either end is off the mesh.
pub fn window(
    mesh: &mut NavMesh,
    index: u16,
    barrier: Vec3,
    outside: Vec3,
    inside: Option<Vec3>,
) -> Option<u32> {
    let out = flat(outside - barrier).normalize_or_zero();
    if out == glam::Vec2::ZERO {
        return None;
    }
    let out = Vec3::new(out.x, 0.0, out.y);
    let start = barrier + out * STANDOFF;
    let end = inside.unwrap_or(barrier - out * STANDOFF);
    mesh.add_link(start, end, REACH, Gate::Window(index), false)
}

/// Adds debris `index`'s link across the pile centred at `centre`, which is
/// `depth` metres through along `across` (a horizontal direction, either
/// way). `None` when either side is off the mesh.
pub fn debris(
    mesh: &mut NavMesh,
    index: u16,
    centre: Vec3,
    across: Vec3,
    depth: f32,
) -> Option<u32> {
    let across = flat(across).normalize_or_zero();
    if across == glam::Vec2::ZERO {
        return None;
    }
    let across = Vec3::new(across.x, 0.0, across.y);
    let reach = depth * 0.5 + STANDOFF;
    mesh.add_link(
        centre - across * reach,
        centre + across * reach,
        REACH,
        Gate::Door(index),
        true,
    )
}

/// The thinner horizontal axis of a box `size` big (x, z): the way through
/// a pile of debris or a window, and how deep it is.
pub fn thin_axis(size: Vec3) -> (Vec3, f32) {
    if size.x <= size.z {
        (Vec3::X, size.x)
    } else {
        (Vec3::Z, size.z)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::mesh::tests::grid;
    use crate::nav::mesh::{Gates, NavMesh};
    use crate::nav::search::{MAX_EXPANSIONS, Searcher};

    /// Outside (x 0..4), a wall (x 4..6), inside (x 6..12).
    fn yard() -> NavMesh {
        let holes: Vec<(u32, u32)> = (0..8).flat_map(|z| [(4, z), (5, z)]).collect();
        NavMesh::build(&grid(12, 8, &holes))
    }

    #[test]
    fn a_window_joins_outside_to_in_once_bare() {
        let mut mesh = yard();
        let barrier = Vec3::new(5.0, 0.0, 4.0);
        let spawn = Vec3::new(1.0, 0.0, 4.0);
        let link = window(&mut mesh, 0, barrier, spawn, None).unwrap();
        let l = mesh.links[link as usize];
        assert!(l.start.x <= 4.0 && l.end.x >= 6.0, "{l:?}");
        assert!(!l.two_way);
        let mut gates = Gates::default();
        let mut searcher = Searcher::new();
        let player = Vec3::new(10.0, 0.0, 1.0);
        let find = |s: &mut Searcher, g: &Gates, from: Vec3, to: Vec3| {
            s.find(
                &mesh,
                g,
                from,
                mesh.locate(from).unwrap(),
                to,
                mesh.locate(to),
                MAX_EXPANSIONS,
            )
        };
        assert!(
            find(&mut searcher, &gates, spawn, player).partial,
            "boarded"
        );
        gates.set_window(0, true);
        assert!(!find(&mut searcher, &gates, spawn, player).partial);
        assert!(
            find(&mut searcher, &gates, player, spawn).partial,
            "one way"
        );
    }

    #[test]
    fn debris_joins_both_ways() {
        let mut mesh = yard();
        let (across, depth) = thin_axis(Vec3::new(2.0, 2.0, 1.5));
        assert_eq!((across, depth), (Vec3::Z, 1.5));
        let link = debris(&mut mesh, 2, Vec3::new(5.0, 0.0, 4.0), Vec3::X, 2.0).unwrap();
        assert!(mesh.links[link as usize].two_way);
        assert_eq!(mesh.links[link as usize].gate, Gate::Door(2));
        let mut gates = Gates::default();
        gates.set_door(2, true);
        let mut searcher = Searcher::new();
        for (from, to) in [
            (Vec3::new(1.0, 0.0, 1.0), Vec3::new(10.0, 0.0, 7.0)),
            (Vec3::new(10.0, 0.0, 7.0), Vec3::new(1.0, 0.0, 1.0)),
        ] {
            let route = searcher.find(
                &mesh,
                &gates,
                from,
                mesh.locate(from).unwrap(),
                to,
                mesh.locate(to),
                MAX_EXPANSIONS,
            );
            assert!(!route.partial);
        }
    }

    #[test]
    fn links_off_the_mesh_are_refused() {
        let mut mesh = yard();
        assert!(
            window(
                &mut mesh,
                0,
                Vec3::new(5.0, 0.0, 30.0),
                Vec3::new(1.0, 0.0, 30.0),
                None
            )
            .is_none()
        );
        assert!(
            window(
                &mut mesh,
                0,
                Vec3::new(5.0, 0.0, 4.0),
                Vec3::new(5.0, 0.0, 4.0),
                None
            )
            .is_none()
        );
    }
}
