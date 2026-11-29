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

/// Zombies that tear at one window at once: the middle spot, then one
/// either side (Black Ops III's `blocker_attack_spots`, `_zm_blockers.gsc`).
pub const ATTACK_SPOTS: usize = 3;
/// The spots stand this far apart along the window (ours: a body's width
/// and a hand's gap)...
pub const ATTACK_SPACING: f32 = 0.7;
/// ...and this far out from the boards, inside the tearing reach.
pub const ATTACK_STANDOFF: f32 = 0.8;
/// A zombie with no spot free waits this far out, behind the three.
pub const WAIT_STANDOFF: f32 = 2.2;

/// A window as the map marks it: its barrier, a point on the side its
/// zombies come from (their spawn), and the point inside they climb to
/// (the spawn's `via`), when the map gives one.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WindowSite {
    pub barrier: Vec3,
    pub outside: Vec3,
    pub inside: Option<Vec3>,
}

impl WindowSite {
    /// The horizontal unit vector from the barrier toward the outside.
    pub fn out(&self) -> Vec3 {
        let out = flat(self.outside - self.barrier).normalize_or_zero();
        Vec3::new(out.x, 0.0, out.y)
    }

    /// Where zombies stand to tear at it, the middle one first.
    pub fn attack_spots(&self) -> [Vec3; ATTACK_SPOTS] {
        let out = self.out();
        let along = Vec3::new(-out.z, 0.0, out.x);
        let spots = super::follow::attack_spots(
            self.barrier + out * ATTACK_STANDOFF,
            along,
            ATTACK_SPOTS,
            ATTACK_SPACING,
        );
        std::array::from_fn(|i| spots[i])
    }

    /// Where a zombie waits while all three spots are taken.
    pub fn wait_spot(&self) -> Vec3 {
        self.barrier + self.out() * WAIT_STANDOFF
    }
}

/// A debris pile or shutter: its centre, the way through it (horizontal,
/// either way), and how deep it is.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DoorSite {
    pub centre: Vec3,
    pub across: Vec3,
    pub depth: f32,
}

/// A Zombies map's windows and doors, numbered as the server numbers them.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Layout {
    pub windows: Vec<WindowSite>,
    pub doors: Vec<DoorSite>,
}

/// The link each window and door got (`None` where an end was off the
/// mesh).
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct LinkIds {
    pub windows: Vec<Option<u32>>,
    pub doors: Vec<Option<u32>>,
}

impl Layout {
    /// Adds every window's and door's link to `mesh`.
    pub fn link(&self, mesh: &mut NavMesh) -> LinkIds {
        LinkIds {
            windows: self
                .windows
                .iter()
                .enumerate()
                .map(|(i, w)| window(mesh, i as u16, w.barrier, w.outside, w.inside))
                .collect(),
            doors: self
                .doors
                .iter()
                .enumerate()
                .map(|(i, d)| debris(mesh, i as u16, d.centre, d.across, d.depth))
                .collect(),
        }
    }

    /// The layout as `# window` and `# door` comment lines, for a
    /// [`super::NavSoup`] fixture.
    pub fn to_text(&self) -> String {
        let v = |p: Vec3| format!("{} {} {}", p.x, p.y, p.z);
        let mut out = String::new();
        for w in &self.windows {
            let inside = w.inside.map_or("- - -".to_owned(), v);
            out += &format!("# window {} {} {}\n", v(w.barrier), v(w.outside), inside);
        }
        for d in &self.doors {
            out += &format!(
                "# door {} {} {} {}\n",
                v(d.centre),
                d.across.x,
                d.across.z,
                d.depth
            );
        }
        out
    }

    /// Reads the `# window` and `# door` lines of `text`.
    pub fn parse(text: &str) -> Result<Self, String> {
        let numbers = |rest: &str| -> Result<Vec<Option<f32>>, String> {
            rest.split_whitespace()
                .map(|w| match w {
                    "-" => Ok(None),
                    w => w.parse().map(Some).map_err(|e| format!("{w}: {e}")),
                })
                .collect()
        };
        let mut layout = Self::default();
        for line in text.lines() {
            if let Some(rest) = line.strip_prefix("# window ") {
                let n = numbers(rest)?;
                let at =
                    |i: usize| -> Option<Vec3> { Some(Vec3::new(n[i]?, n[i + 1]?, n[i + 2]?)) };
                if n.len() != 9 {
                    return Err(format!("window: {line}"));
                }
                layout.windows.push(WindowSite {
                    barrier: at(0).ok_or(line)?,
                    outside: at(3).ok_or(line)?,
                    inside: at(6),
                });
            } else if let Some(rest) = line.strip_prefix("# door ") {
                let n: Option<Vec<f32>> = numbers(rest)?.into_iter().collect();
                let n = n.filter(|n| n.len() == 6).ok_or(format!("door: {line}"))?;
                layout.doors.push(DoorSite {
                    centre: Vec3::new(n[0], n[1], n[2]),
                    across: Vec3::new(n[3], 0.0, n[4]),
                    depth: n[5],
                });
            }
        }
        Ok(layout)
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

    #[test]
    fn attack_spots_stand_outside_in_reach_of_the_boards() {
        let site = WindowSite {
            barrier: Vec3::new(5.0, 0.0, 4.0),
            outside: Vec3::new(1.0, 0.0, 4.0),
            inside: Some(Vec3::new(8.0, 0.0, 4.0)),
        };
        let spots = site.attack_spots();
        assert!((spots[0] - Vec3::new(4.2, 0.0, 4.0)).length() < 1e-5);
        for spot in spots {
            assert!(spot.x < 5.0, "outside: {spot}");
            assert!(spot.distance(site.barrier) < 1.5, "in reach: {spot}");
        }
        assert!((spots[1].z - spots[2].z).abs() > 1.3, "either side");
        assert!(site.wait_spot().x < spots[0].x);
    }

    #[test]
    fn a_layout_round_trips_through_text() {
        let layout = Layout {
            windows: vec![
                WindowSite {
                    barrier: Vec3::new(5.0, 0.0, 4.0),
                    outside: Vec3::new(1.0, 0.0, 4.0),
                    inside: None,
                },
                WindowSite {
                    barrier: Vec3::new(5.0, 0.0, 6.0),
                    outside: Vec3::new(1.0, 0.0, 6.5),
                    inside: Some(Vec3::new(8.0, 0.25, 6.0)),
                },
            ],
            doors: vec![DoorSite {
                centre: Vec3::new(5.0, 0.0, 2.0),
                across: Vec3::X,
                depth: 0.4,
            }],
        };
        assert_eq!(Layout::parse(&layout.to_text()), Ok(layout.clone()));
        let mut mesh = yard();
        let ids = layout.link(&mut mesh);
        assert_eq!(ids.windows.len(), 2);
        assert!(ids.doors[0].is_some());
    }
}
