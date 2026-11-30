#![forbid(unsafe_code)]

pub mod ai;
pub mod content;
pub mod engine;
pub mod mapgen;
pub mod math;

#[doc(hidden)]
#[path = "engine/bootstrap/combat.rs"]
pub mod combat;
#[doc(hidden)]
#[path = "engine/bootstrap/economy.rs"]
pub mod economy;
#[doc(hidden)]
#[path = "engine/bootstrap/nav.rs"]
pub mod nav;
#[doc(hidden)]
#[path = "engine/bootstrap/rules.rs"]
pub mod rules;
