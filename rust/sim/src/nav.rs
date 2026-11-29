//! Navigation for the Zombies horde: a navigation mesh of convex polygons,
//! the links that join its pieces (windows and debris), A* over it, string
//! pulling, and the path following each zombie and hound runs.
//!
//! Black Ops' zombies walk the map's navigation mesh: they come to a window
//! from outside, tear its boards, climb in, then hunt the nearest player
//! through every door and cleared debris, re-pathing as the player moves
//! and fanning out instead of walking in one file. This module is that
//! behaviour with no engine in it, so the server's horde and these tests run
//! the same code:
//!
//! - [`mesh`]: the mesh ([`NavMesh`]), built from the polygons the server's
//!   bake produces (Godot's `NavigationServer3D`, from the map's collision),
//!   with vertices welded, edges joined, and a grid to find the polygon
//!   under a point. [`Link`]s join pieces the bake leaves apart: a window is
//!   a one-way link from outside to in, open once its boards are gone; a
//!   debris pile is a two-way link, open once bought. [`Gates`] says which
//!   are open.
//! - [`search`]: A* from polygon to polygon (through open links only), then
//!   the funnel algorithm, giving the corners to walk.
//! - [`links`]: where a map's windows and debris put their links.
//! - [`follow`]: one walker's cached path, when it re-paths (Black Ops III's
//!   `zombieUpdateGoal` cadence), its zigzag, its stuck check, and how many
//!   searches the whole horde may run in one tick ([`Budget`]).
//! - [`walker`]: the entry point for anything that walks the mesh: what the
//!   horde shares each tick ([`Pathing`]) and one body's follower with its
//!   own speed and radius ([`Walker`]).
//!
//! Everything is deterministic: the same mesh, gates, positions, and seeds
//! give the same paths on every machine (no clock, no stateful randomness,
//! no iteration over hash maps).

pub mod follow;
pub mod links;
pub mod mesh;
pub mod search;
pub mod walker;

pub use follow::{Budget, FollowRules, Follower, Steer};
pub use mesh::{Gate, Gates, Link, NavMesh, NavSoup};
pub use links::{DoorSite, Layout, LinkIds, WindowSite};
pub use search::{Corner, Route, Searcher};
pub use walker::{Pathing, Walker};

/// One Black Ops (Quake-lineage) world unit, in metres: an inch.
pub const UNIT: f32 = 0.0254;
