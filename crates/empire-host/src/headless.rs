//! A synchronous desktop match for tools that drive the simulation without a wall clock.
use std::io;

use empire_sim::engine::{Engine, World};

use crate::{
    match_files,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};

pub struct HeadlessMatch {
    engine: Engine,
}

impl HeadlessMatch {
    pub fn open(registry: &[u8], settings: &SkeletonMatch) -> io::Result<Self> {
        let (registry, config) = skeleton_match::opening(registry, PACKAGED_CATALOG, settings)?;
        let (engine, _) = match_files::create_engine(registry, config)?;
        Ok(Self { engine })
    }

    pub fn world(&self) -> &World {
        self.engine.world()
    }

    /// Keep the latest tick's event batch, as the live host does when publishing to consumers.
    pub fn step(&mut self) {
        if self.engine.world().tick > 0 {
            self.engine.world_mut().events.clear();
        }
        self.engine.step(&[]);
    }
}
