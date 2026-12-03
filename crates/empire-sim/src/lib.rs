#![forbid(unsafe_code)]

pub mod ai;
pub mod batch;
pub mod combat;
pub mod content;
pub mod desktop_ai;
pub mod economy;
pub mod engine;
pub mod mapgen;
pub mod math;
pub mod mechanics;
pub mod nav;
pub mod regiments;
pub mod rules;

#[cfg(all(target_arch = "wasm32", feature = "wasm"))]
mod wasm;
