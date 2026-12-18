//! Fixed defences hold until defeated. A beast that was lured down a trail
//! no longer bars the ford at the other end of the district. A return to the
//! marker still interrupts the capture. Never grant vision of unseen beasts.
use super::{Region, Territory, World, living};
use empire_contracts::generated::{MapRegion, RegionBlockerKind, Vec2i};

fn on_watch(kind: &RegionBlockerKind, range: Option<i32>, flag: &Vec2i, x: i32, y: i32) -> bool {
    let Some(tiles) = range.filter(|_| *kind == RegionBlockerKind::WildBeasts) else {
        return true;
    };
    let dx = i64::from(x) - (i64::from(flag.x) * 1000 + 500);
    let dy = i64::from(y) - (i64::from(flag.y) * 1000 + 500);
    dx * dx + dy * dy <= (i64::from(tiles) * 1000).pow(2)
}

impl Region {
    pub(super) fn guards<'a>(
        &'a self,
        world: &'a World,
        def: &'a MapRegion,
        range: Option<i32>,
    ) -> impl Iterator<Item = u32> + 'a {
        // start() stores the spawned ids in placement order. The role is
        // immutable map data; no second list to persist or synchronize.
        let roles = def
            .blockers
            .iter()
            .flatten()
            .flat_map(|b| b.placement_indices.iter().map(|_| &b.kind));
        self.blockers
            .iter()
            .copied()
            .zip(roles)
            .filter_map(move |(id, kind)| {
                let e = world.entities.get(id)?;
                (living(e) && on_watch(kind, range, &def.capture_tile, e.x, e.y)).then_some(id)
            })
    }
}

impl Territory {
    pub(crate) fn blocker_ids<'a>(&'a self, world: &'a World) -> impl Iterator<Item = u32> + 'a {
        let defs = &world.map.territory.as_ref().expect("territory map").regions;
        let range = self.config.wild_guard_radius_tiles;
        self.regions
            .iter()
            .zip(defs)
            .flat_map(move |(region, def)| region.guards(world, def, range))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_last_step_can_draw_a_beast_off_a_flag_but_not_move_a_camp() {
        let flag = Vec2i { x: 43, y: 43 };
        let beast = RegionBlockerKind::WildBeasts;
        assert!(on_watch(&beast, Some(8), &flag, 43_500, 51_500));
        assert!(!on_watch(&beast, Some(8), &flag, 43_500, 51_501));
        // Blackwood, seed 3775. The original living guard had chased a
        // scout 27.48 tiles south, freezing this marker for an entire hour.
        assert!(!on_watch(&beast, Some(8), &flag, 42_140, 70_950));
        assert!(on_watch(&beast, None, &flag, 42_140, 70_950));
        assert!(on_watch(
            &RegionBlockerKind::BanditCamp,
            Some(8),
            &flag,
            42_140,
            70_950
        ));
    }
}
