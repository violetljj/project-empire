#![forbid(unsafe_code)]

//! Simulation hosting and local player presentation independent of the desktop renderer.

mod actor_view;
pub mod battlefield;
pub mod blackwood;
mod clock;
mod engine_runner;
pub mod fake;
pub mod headless;
pub mod hud;
pub mod input;
mod last_seen;
pub mod match_files;
pub mod network;
#[doc(hidden)]
pub mod profile;
pub mod replay;
pub mod runner;
pub mod runtime;
mod saves;
pub mod scenarios;
pub mod skeleton_match;
pub mod view;

pub use clock::SimSpeed;
pub use engine_runner::EngineRunner;

#[cfg(test)]
mod session_tests;
