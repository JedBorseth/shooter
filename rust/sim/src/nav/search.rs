//! A* across the mesh's polygons, then string pulling (the "simple stupid
//! funnel" algorithm) to turn the corridor into corners to walk.
//!
//! A search node is a polygon, entered at the middle of the edge it was
//! reached through (or at a link's landing). The cost is the distance
//! between those entry points; the heuristic is the straight line to the
//! goal. Ties break on polygon index, so a search always expands the same
//! nodes in the same order. When the goal cannot be reached (a shut door,
//! a boarded window) or the search runs out of expansions, the route ends
//! at the reached polygon nearest the goal and is marked partial.

use std::cmp::Ordering;
use std::collections::BinaryHeap;

use glam::Vec3;

use super::mesh::{Gates, NONE, NavMesh, cross, flat};

/// Expansions one search may make before it settles for the nearest
/// polygon so far. Warehouse's mesh has about this many polygons, so a
/// search across the whole map fits; a hopeless one stops here.
pub const MAX_EXPANSIONS: u32 = 4096;

/// A corner of a path.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Corner {
    pub at: Vec3,
    /// When set, this corner is where link `link` starts: walk straight
    /// from here to the next corner, its landing.
    pub link: Option<u32>,
}

/// A path found by [`Searcher::find`].
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Route {
    /// The corners to walk to, in order; the last is the goal (or the
    /// nearest reachable point to it).
    pub corners: Vec<Corner>,
    /// The goal could not be reached; the route gets as near as it can.
    pub partial: bool,
    /// Polygons expanded, for the budget.
    pub expanded: u32,
}

impl Route {
    pub fn end(&self) -> Option<Vec3> {
        self.corners.last().map(|c| c.at)
    }

    /// Length along the corners from `from`.
    pub fn length_from(&self, from: Vec3) -> f32 {
        let mut at = from;
        let mut total = 0.0;
        for c in &self.corners {
            total += at.distance(c.at);
            at = c.at;
        }
        total
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Via {
    Start,
    /// Through edge `e` of the parent polygon.
    Edge(u32, usize),
    /// Along link `l` (backwards when set).
    Link(u32, u32, bool),
}

#[derive(Clone, Copy, Debug, PartialEq)]
struct Open {
    f: f32,
    poly: u32,
}

impl Eq for Open {}

impl Ord for Open {
    fn cmp(&self, other: &Self) -> Ordering {
        // A max-heap: the lowest cost first, then the lowest index.
        other
            .f
            .total_cmp(&self.f)
            .then_with(|| other.poly.cmp(&self.poly))
    }
}

impl PartialOrd for Open {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

/// A* scratch space, kept between searches so they do not allocate. The
/// server keeps one for the whole horde.
#[derive(Clone, Debug, Default)]
pub struct Searcher {
    stamp: Vec<u32>,
    generation: u32,
    cost: Vec<f32>,
    entry: Vec<Vec3>,
    via: Vec<Via>,
    closed: Vec<bool>,
    heap: BinaryHeap<Open>,
}

impl Searcher {
    pub fn new() -> Self {
        Self::default()
    }

    fn reset(&mut self, size: usize) {
        if self.stamp.len() != size {
            self.stamp = vec![0; size];
            self.cost = vec![0.0; size];
            self.entry = vec![Vec3::ZERO; size];
            self.via = vec![Via::Start; size];
            self.closed = vec![false; size];
            self.generation = 0;
        }
        self.generation = self.generation.wrapping_add(1);
        if self.generation == 0 {
            self.stamp.fill(0);
            self.generation = 1;
        }
        self.heap.clear();
    }

    fn seen(&self, p: u32) -> bool {
        self.stamp[p as usize] == self.generation
    }

    /// The path from `start` (on polygon `start_poly`) to `goal` (on
    /// `goal_poly`, or off the mesh: `None`), through open gates only.
    #[allow(clippy::too_many_arguments)]
    pub fn find(
        &mut self,
        mesh: &NavMesh,
        gates: &Gates,
        start: Vec3,
        start_poly: u32,
        goal: Vec3,
        goal_poly: Option<u32>,
        max_expansions: u32,
    ) -> Route {
        self.find_with_clearance(
            mesh,
            gates,
            start,
            start_poly,
            goal,
            goal_poly,
            max_expansions,
            0.0,
        )
    }

    /// Like [`Self::find`], skipping internal edges that lack `clearance`
    /// metres of room from the mesh's border edges (for walkers wider than
    /// the bake's agent radius, such as The Big Cat).
    #[allow(clippy::too_many_arguments)]
    pub fn find_with_clearance(
        &mut self,
        mesh: &NavMesh,
        gates: &Gates,
        start: Vec3,
        start_poly: u32,
        goal: Vec3,
        goal_poly: Option<u32>,
        max_expansions: u32,
        clearance: f32,
    ) -> Route {
        self.reset(mesh.polys.len());
        let s = start_poly as usize;
        self.stamp[s] = self.generation;
        self.cost[s] = 0.0;
        self.entry[s] = start;
        self.via[s] = Via::Start;
        self.closed[s] = false;
        self.heap.push(Open {
            f: start.distance(goal),
            poly: start_poly,
        });
        let mut best = (f32::MAX, start_poly);
        let mut expanded = 0;
        let mut reached = None;
        while let Some(Open { poly, .. }) = self.heap.pop() {
            let p = poly as usize;
            if self.closed[p] {
                continue;
            }
            self.closed[p] = true;
            if Some(poly) == goal_poly {
                reached = Some(poly);
                break;
            }
            expanded += 1;
            if expanded > max_expansions {
                break;
            }
            let here = self.entry[p];
            let g = self.cost[p];
            if goal_poly.is_none() || expanded > 0 {
                // How near this polygon comes to the goal, should it be
                // out of reach.
                let near = mesh.closest_on_poly(poly, flat(goal));
                let h = near.distance(flat(goal)) + (mesh.height(poly, near) - goal.y).abs();
                if h < best.0 || (h == best.0 && poly < best.1) {
                    best = (h, poly);
                }
            }
            let neighbours = &mesh.polys[p].neighbours;
            for (e, &q) in neighbours.iter().enumerate() {
                if q == NONE {
                    continue;
                }
                let (a, b) = mesh.edge(poly, e);
                if clearance > 0.0
                    && poly != start_poly
                    && Some(q) != goal_poly
                    && !mesh.edge_clear(a, b, clearance)
                {
                    continue;
                }
                let entry = entry_point(here, goal, a, b);
                self.relax(q, g + here.distance(entry), entry, Via::Edge(poly, e), goal);
            }
            for &(link, backwards) in mesh.links_from(poly) {
                let l = &mesh.links[link as usize];
                if !gates.passable(l.gate) {
                    continue;
                }
                let (from, to, q) = if backwards {
                    (l.end, l.start, l.from)
                } else {
                    (l.start, l.end, l.to)
                };
                let cost = g + here.distance(from) + from.distance(to);
                self.relax(q, cost, to, Via::Link(poly, link, backwards), goal);
            }
        }
        let (end_poly, end, partial) = match reached {
            Some(p) => (p, goal, false),
            None => {
                let p = best.1;
                let near = mesh.closest_on_poly(p, flat(goal));
                let y = mesh.height(p, near);
                (p, Vec3::new(near.x, y, near.y), true)
            }
        };
        let mut corners = self.pull(mesh, start, end_poly, end);
        smooth(mesh, start, start_poly, &mut corners);
        Route {
            corners,
            partial,
            expanded,
        }
    }

    fn relax(&mut self, q: u32, cost: f32, entry: Vec3, via: Via, goal: Vec3) {
        let i = q as usize;
        if self.seen(q) {
            if self.closed[i] || cost >= self.cost[i] {
                return;
            }
        } else {
            self.stamp[i] = self.generation;
            self.closed[i] = false;
        }
        self.cost[i] = cost;
        self.entry[i] = entry;
        self.via[i] = via;
        self.heap.push(Open {
            f: cost + entry.distance(goal),
            poly: q,
        });
    }

    /// The corridor back from `end_poly`, funnelled into corners.
    fn pull(&self, mesh: &NavMesh, start: Vec3, end_poly: u32, end: Vec3) -> Vec<Corner> {
        // Walk back to the start, collecting each step.
        let mut steps = Vec::new();
        let mut p = end_poly;
        for _ in 0..mesh.polys.len() + 1 {
            match self.via[p as usize] {
                Via::Start => break,
                step @ Via::Edge(parent, _) | step @ Via::Link(parent, _, _) => {
                    steps.push(step);
                    p = parent;
                }
            }
        }
        steps.reverse();
        // Funnel each stretch between links.
        let mut corners = Vec::new();
        let mut portals: Vec<(Vec3, Vec3)> = vec![(start, start)];
        for step in steps {
            match step {
                Via::Edge(parent, e) => {
                    // Leaving a counter-clockwise polygon through edge a -> b,
                    // b is on the walker's left.
                    let (a, b) = mesh.edge(parent, e);
                    portals.push((b, a));
                }
                Via::Link(_, link, backwards) => {
                    let l = &mesh.links[link as usize];
                    let (from, to) = if backwards {
                        (l.end, l.start)
                    } else {
                        (l.start, l.end)
                    };
                    portals.push((from, from));
                    funnel(&portals, &mut corners);
                    let landing = corners.len() >= 2 && corners[corners.len() - 2].link.is_some();
                    if !landing
                        && let Some(last) = corners.last_mut()
                        && last.link.is_none()
                    {
                        last.link = Some(link);
                    } else {
                        corners.push(Corner {
                            at: from,
                            link: Some(link),
                        });
                    }
                    corners.push(Corner { at: to, link: None });
                    portals.clear();
                    portals.push((to, to));
                }
                Via::Start => {}
            }
        }
        portals.push((end, end));
        funnel(&portals, &mut corners);
        corners
    }
}

/// Where a search enters the edge `a`-`b` coming from `here` toward `goal`:
/// where the straight line crosses it, or the nearer end when it misses,
/// kept a little off the ends. Better than the edge's middle at keeping
/// the corridor taut across a mesh of small triangles.
fn entry_point(here: Vec3, goal: Vec3, a: Vec3, b: Vec3) -> Vec3 {
    let (h, g, fa, fb) = (flat(here), flat(goal), flat(a), flat(b));
    let edge = fb - fa;
    let line = g - h;
    let denom = cross(line, edge);
    let t = if denom.abs() < 1e-9 {
        0.5
    } else {
        cross(fa - h, line) / denom
    };
    let t = t.clamp(0.05, 0.95);
    a + (b - a) * t
}

/// Drops corners the walker can skip: a corner goes when the mesh is
/// clear straight from the point before it to the one after. Link ends
/// stay.
fn smooth(mesh: &NavMesh, start: Vec3, start_poly: u32, corners: &mut Vec<Corner>) {
    let mut anchor = start;
    let mut anchor_poly = Some(start_poly);
    let mut i = 0;
    while i < corners.len() {
        let corner = corners[i];
        let landing = i > 0 && corners[i - 1].link.is_some();
        if corner.link.is_none() && !landing && i + 1 < corners.len() {
            let next = corners[i + 1].at;
            if clear(mesh, anchor, anchor_poly, next) {
                corners.remove(i);
                continue;
            }
        }
        anchor = corner.at;
        anchor_poly = None;
        i += 1;
    }
}

/// Whether the mesh is clear from `from` (on `poly`, when known) straight
/// to `to`, at about one height.
fn clear(mesh: &NavMesh, from: Vec3, poly: Option<u32>, to: Vec3) -> bool {
    if (to.y - from.y).abs() > 1.0 {
        return false;
    }
    let (from, poly) = match poly {
        Some(p) => (from, p),
        None => {
            // A corner sits on a polygon's edge: start a hair along the
            // way, inside the polygon the line leaves through.
            let step = (to - from).normalize_or_zero() * 0.01;
            let nudged = from + step;
            match mesh.locate(nudged) {
                Some(p) => (nudged, p),
                None => return false,
            }
        }
    };
    mesh.raycast(poly, from, to).clear
}

/// The simple stupid funnel algorithm (Mononen) over `portals` (left,
/// right as the walker sees them), from the first portal's point to the
/// last's. Pushes the corners after the start, ending with the last point.
pub fn funnel(portals: &[(Vec3, Vec3)], out: &mut Vec<Corner>) {
    let Some(&(start, _)) = portals.first() else {
        return;
    };
    let push = |out: &mut Vec<Corner>, at: Vec3| {
        if out.last().is_none_or(|c: &Corner| c.at != at) {
            out.push(Corner { at, link: None });
        }
    };
    let f = flat;
    let mut apex = start;
    let mut left = start;
    let mut right = start;
    let (mut left_i, mut right_i) = (0usize, 0usize);
    let mut i = 1;
    let mut guard = 0;
    while i < portals.len() {
        guard += 1;
        if guard > portals.len() * portals.len() + 16 {
            break;
        }
        let (l, r) = portals[i];
        let to = |p: Vec3| f(p) - f(apex);
        // Tighten the right side: the new right must not be right of the
        // current right.
        if cross(to(right), to(r)) >= 0.0 {
            if apex == right || cross(to(left), to(r)) < 0.0 {
                right = r;
                right_i = i;
            } else {
                // Right crosses over left: left is a corner.
                push(out, left);
                apex = left;
                right = apex;
                right_i = left_i;
                i = left_i + 1;
                continue;
            }
        }
        let to = |p: Vec3| f(p) - f(apex);
        if cross(to(left), to(l)) <= 0.0 {
            if apex == left || cross(to(right), to(l)) > 0.0 {
                left = l;
                left_i = i;
            } else {
                push(out, right);
                apex = right;
                left = apex;
                left_i = right_i;
                i = right_i + 1;
                continue;
            }
        }
        i += 1;
    }
    if let Some(&(end, _)) = portals.last() {
        push(out, end);
    }
}

/// The point along `corners` (walked from `from`) `distance` metres on, or
/// the last corner when the path is shorter.
pub fn along(from: Vec3, corners: &[Corner], distance: f32) -> Vec3 {
    let mut at = from;
    let mut left = distance;
    for c in corners {
        let leg = at.distance(c.at);
        if leg >= left && leg > 0.0 {
            return at + (c.at - at) * (left / leg);
        }
        left -= leg;
        at = c.at;
    }
    at
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::mesh::tests::grid;
    use crate::nav::mesh::{Gate, Gates};

    fn route(mesh: &NavMesh, gates: &Gates, from: Vec3, to: Vec3) -> Route {
        let start = mesh.locate(from).unwrap();
        let goal = mesh.locate(to);
        Searcher::new().find(mesh, gates, from, start, to, goal, MAX_EXPANSIONS)
    }

    #[test]
    fn a_straight_shot_is_one_corner() {
        let mesh = NavMesh::build(&grid(6, 6, &[]));
        let to = Vec3::new(5.5, 0.0, 5.0);
        let r = route(&mesh, &Gates::default(), Vec3::new(0.5, 0.0, 0.5), to);
        assert!(!r.partial);
        assert_eq!(r.corners.len(), 1, "{:?}", r.corners);
        assert_eq!(r.end(), Some(to));
    }

    #[test]
    fn goes_round_a_wall_by_its_end_and_hugs_the_corner() {
        // A wall along x = 3 from z = 0 to 4; the gap is at z 4..6.
        let holes: Vec<(u32, u32)> = (0..4).map(|z| (3, z)).collect();
        let mesh = NavMesh::build(&grid(7, 6, &holes));
        let from = Vec3::new(1.5, 0.0, 1.0);
        let to = Vec3::new(5.5, 0.0, 1.0);
        let r = route(&mesh, &Gates::default(), from, to);
        assert!(!r.partial);
        // Round the wall's two corners at (3, 4) and (4, 4).
        assert_eq!(r.corners.len(), 3, "{:?}", r.corners);
        assert!(r.corners[0].at.distance(Vec3::new(3.0, 0.0, 4.0)) < 1e-4);
        assert!(r.corners[1].at.distance(Vec3::new(4.0, 0.0, 4.0)) < 1e-4);
        let length = r.length_from(from);
        let shortest =
            from.distance(Vec3::new(3.0, 0.0, 4.0)) + 1.0 + Vec3::new(4.0, 0.0, 4.0).distance(to);
        assert!((length - shortest).abs() < 1e-3, "{length} vs {shortest}");
    }

    #[test]
    fn the_same_inputs_give_the_same_path() {
        let holes: Vec<(u32, u32)> = (1..9)
            .map(|z| (5, z))
            .chain((0..6).map(|x| (x, 5)))
            .collect();
        let mesh = NavMesh::build(&grid(10, 10, &holes));
        let from = Vec3::new(0.5, 0.0, 9.5);
        let to = Vec3::new(9.5, 0.0, 0.5);
        let mut searcher = Searcher::new();
        let start = mesh.locate(from).unwrap();
        let goal = mesh.locate(to);
        let gates = Gates::default();
        let first = searcher.find(&mesh, &gates, from, start, to, goal, MAX_EXPANSIONS);
        for _ in 0..5 {
            // A fresh searcher and a reused one agree, bit for bit.
            let again = Searcher::new().find(&mesh, &gates, from, start, to, goal, MAX_EXPANSIONS);
            assert_eq!(again, first);
            let reused = searcher.find(&mesh, &gates, from, start, to, goal, MAX_EXPANSIONS);
            assert_eq!(reused, first);
        }
        assert!(!first.partial);
    }

    /// Two rooms, 0..4 and 6..10 along x, with nothing between: only links
    /// join them.
    fn two_rooms() -> NavMesh {
        let holes: Vec<(u32, u32)> = (0..4).flat_map(|z| [(4, z), (5, z)]).collect();
        NavMesh::build(&grid(10, 4, &holes))
    }

    #[test]
    fn a_door_link_joins_rooms_only_while_open() {
        let mut mesh = two_rooms();
        assert_eq!(mesh.islands(), 2);
        let door = mesh
            .add_link(
                Vec3::new(3.9, 0.0, 2.0),
                Vec3::new(6.1, 0.0, 2.0),
                0.5,
                Gate::Door(0),
                true,
            )
            .unwrap();
        let from = Vec3::new(1.0, 0.0, 1.0);
        let to = Vec3::new(9.0, 0.0, 3.0);
        let mut gates = Gates::default();
        let shut = route(&mesh, &gates, from, to);
        assert!(shut.partial, "the debris is still there");
        assert!(shut.end().unwrap().x <= 4.0 + 1e-4);
        gates.set_door(0, true);
        let open = route(&mesh, &gates, from, to);
        assert!(!open.partial);
        let at_link = open
            .corners
            .iter()
            .position(|c| c.link == Some(door))
            .unwrap();
        assert!(open.corners[at_link].at.distance(Vec3::new(4.0, 0.0, 2.0)) < 0.2);
        assert!(
            open.corners[at_link + 1]
                .at
                .distance(Vec3::new(6.0, 0.0, 2.0))
                < 0.2
        );
        // Two-way: back again.
        let back = route(&mesh, &gates, to, from);
        assert!(!back.partial);
    }

    #[test]
    fn a_window_link_is_one_way_and_waits_for_the_boards() {
        let mut mesh = two_rooms();
        let window = mesh
            .add_link(
                Vec3::new(3.9, 0.0, 2.0),
                Vec3::new(6.1, 0.0, 2.0),
                0.5,
                Gate::Window(0),
                false,
            )
            .unwrap();
        let outside = Vec3::new(1.0, 0.0, 2.0);
        let inside = Vec3::new(8.0, 0.0, 2.0);
        let mut gates = Gates::default();
        assert!(route(&mesh, &gates, outside, inside).partial, "boarded");
        gates.set_window(0, true);
        let r = route(&mesh, &gates, outside, inside);
        assert!(!r.partial);
        assert!(r.corners.iter().any(|c| c.link == Some(window)));
        assert!(
            route(&mesh, &gates, inside, outside).partial,
            "no way back out"
        );
    }

    #[test]
    fn an_unreachable_goal_ends_at_the_nearest_reachable_point() {
        let mesh = two_rooms();
        let r = route(
            &mesh,
            &Gates::default(),
            Vec3::new(1.0, 0.0, 1.0),
            Vec3::new(8.0, 0.0, 3.5),
        );
        assert!(r.partial);
        let end = r.end().unwrap();
        assert!(
            (end.x - 4.0).abs() < 1e-4 && (end.z - 3.5).abs() < 1e-4,
            "{end}"
        );
    }

    #[test]
    fn along_walks_the_corners() {
        let corners = [
            Corner {
                at: Vec3::new(3.0, 0.0, 0.0),
                link: None,
            },
            Corner {
                at: Vec3::new(3.0, 0.0, 4.0),
                link: None,
            },
        ];
        assert_eq!(along(Vec3::ZERO, &corners, 5.0), Vec3::new(3.0, 0.0, 2.0));
        assert_eq!(along(Vec3::ZERO, &corners, 50.0), Vec3::new(3.0, 0.0, 4.0));
    }

    #[test]
    fn clearance_skips_narrow_gaps_and_takes_a_wide_route() {
        // Wall along x = 4 with a 1 m gap at z = 1..2 (too narrow for
        // clearance 0.6) and a 3 m wide opening at z = 5..8.
        let holes: Vec<(u32, u32)> = [0, 2, 3, 4].into_iter().map(|z| (4, z)).collect();
        let mesh = NavMesh::build(&grid(9, 8, &holes));
        let from = Vec3::new(1.5, 0.0, 1.5);
        let to = Vec3::new(7.5, 0.0, 1.5);
        let gates = Gates::default();
        let mut searcher = Searcher::new();
        let start = mesh.locate(from).unwrap();
        let goal = mesh.locate(to);
        // Zero clearance: straight through the 1 m gap at z = 1.5.
        let narrow =
            searcher.find_with_clearance(&mesh, &gates, from, start, to, goal, MAX_EXPANSIONS, 0.0);
        assert!(!narrow.partial);
        assert!(narrow.length_from(from) < 7.0, "{narrow:?}");
        // Clearance 0.6 m: cannot fit through the 1 m gap (0.5 m to each side),
        // so it routes down through the wide opening at z >= 5.
        let wide =
            searcher.find_with_clearance(&mesh, &gates, from, start, to, goal, MAX_EXPANSIONS, 0.6);
        assert!(!wide.partial);
        assert!(
            wide.corners.iter().any(|c| c.at.z >= 4.9),
            "expected detour through wide opening, got {:?}",
            wide.corners
        );
    }
}
