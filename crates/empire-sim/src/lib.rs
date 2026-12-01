#![forbid(unsafe_code)]

pub mod ai;
pub mod combat;
pub mod content;
pub mod economy;
pub mod engine;
pub mod mapgen;
pub mod math;
mod mechanics;
pub mod nav;
pub mod rules;

#[cfg(all(target_arch = "wasm32", feature = "wasm"))]
mod wasm;
