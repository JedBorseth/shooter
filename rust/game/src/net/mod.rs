//! Networking on the engine side: the ENet transport, the dedicated server,
//! server queries (the query port, and asking a server before joining it),
//! the client, and remote players. Protocol, prediction, and interpolation
//! logic live in `shooter_sim::net`.

mod bots;
mod class_dict;
mod client;
mod horde;
mod horde_view;
pub(crate) mod killcam;
mod machines;
mod match_log;
mod query;
mod remote;
mod server;
mod snd_plan;
mod transport;
pub mod zombie_nav;
