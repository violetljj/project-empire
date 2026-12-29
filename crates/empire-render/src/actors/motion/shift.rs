//! A reservation isn't a stroke. Work has a destination, an approach,
//! planted feet and a release. The actual order stays with the host.
use super::{DesktopEntityActivity as Activity, EntityView, Frame, vat::VatBake};
use crate::harvest::station;
use bevy::prelude::*;
use empire_contracts::generated::{
    EntityActionState, EntityDefFootprintShape, ResidentState, VillagerRole,
};

pub(super) fn tool(activity: Activity, role: Option<VillagerRole>) -> Option<&'static str> {
    match activity {
        Activity::Gather => Some(match role {
            Some(VillagerRole::Lumberjack) => "gather",
            Some(VillagerRole::StoneMiner | VillagerRole::GoldMiner) => "mine",
            _ => "forage",
        }),
        Activity::Build => Some("build"),
        _ => None,
    }
}

// Walking already crossfades from the last key. On stop, alarm, pickup
// or tool change, don't play a further idle grace period with the old tool.
pub(super) fn releasing(bake: &VatBake, clip: u32) -> bool {
    matches!(
        bake.clip_names.get(clip as usize).map(String::as_str),
        Some("build" | "mine" | "forage")
    ) || (bake.find("gather") == Some(clip) && bake.find("build").is_some())
}

struct Touch {
    // The host knows which side of an arcade is accessible. Keep its
    // bearing for those, for fields, and for non-rectangular targets.
    wall: Option<Vec2>,
    remote: bool,
    planting: bool,
}

impl Frame<'_> {
    // A stalled gather/build order can have no waypoints and still be
    // nowhere near its target. Check only a visible target of our own order.
    fn touch(&self, e: &EntityView) -> Option<Touch> {
        let view = self.current;
        let player = view
            .player_view
            .as_ref()
            .filter(|p| p.player_id == e.owner_id)?;
        let own = &player.own_entities;
        let actor = &own[own.binary_search_by_key(&e.id, |r| r.id).ok()?];
        let lost = Touch {
            wall: None,
            remote: true,
            planting: false,
        };
        let id = match e.activity {
            Activity::Build => actor.target_entity_id,
            Activity::Gather => actor.gather_target_id,
            _ => None,
        };
        let Some(site) = id
            .and_then(|id| view.entities.binary_search_by_key(&id, |r| r.id).ok())
            .map(|i| &view.entities[i])
        else {
            return Some(lost);
        };
        if !player.is_visible(site.x.div_euclid(1000), site.y.div_euclid(1000)) {
            return Some(lost);
        }
        let key = view.model_ids.get(site.model_index as usize)?;
        let def = player.resolved_defs.get(key.as_str())?;
        let footprint = &def.footprint;
        let center = Vec2::new((site.x - e.x) as f32, (site.y - e.y) as f32);
        let radius = e.radius_milli as f32;
        // This is a visual envelope, not a second path or production test.
        // Leave room for a repairer's outstretched arm and a deposit's hull.
        let (wall, remote) = if footprint.shape == EntityDefFootprintShape::Circle {
            let reach = radius + site.radius_milli as f32 + 300.;
            (None, center.length_squared() > reach * reach)
        } else {
            let lot = own
                .binary_search_by_key(&site.id, |r| r.id)
                .ok()
                .map(|i| &own[i]);
            let half = station::extent(
                def,
                lot.and_then(|r| r.footprint_tiles_x),
                lot.and_then(|r| r.footprint_tiles_y),
            );
            let gap = station::face(center, half);
            let solid = footprint.blocks_movement
                && footprint.arcade_width.is_none()
                && !footprint.is_gate
                && gap.length_squared() > 1.;
            (
                solid.then_some(gap),
                gap.length_squared() > (radius + 500.).max(740.).powi(2),
            )
        };
        Some(Touch {
            wall,
            remote: remote || site.death_tick.is_some() || site.activity == Activity::Death,
            planting: actor.action == EntityActionState::Building
                && !footprint.blocks_movement
                && def.resource_node.as_ref().is_some_and(|r| r.is_farm),
        })
    }

    pub(super) fn work_heading(&self, e: &EntityView, shown: Quat) -> Option<Quat> {
        if matches!(e.activity, Activity::Build | Activity::Gather) {
            let wall = self.touch(e)?.wall?;
            Some(Quat::from_rotation_y(wall.x.atan2(wall.y)))
        } else if e.activity == Activity::Idle
            && e.carrying.is_some()
            && self
                .current
                .city_entities
                .get(&e.id)
                .is_some_and(|p| !p.away && p.resident_state == Some(ResidentState::Hauling))
        {
            // At pickup the sim has the load but not the outbound path
            // until the next tick. Don't turn back to the inbound bearing.
            Some(shown)
        } else {
            Some(station::at(self.current, e)?.facing)
        }
    }

    pub(super) fn work_clip(&self, e: &EntityView, bake: &VatBake, distance: f32) -> Option<u32> {
        let post = match e.activity {
            Activity::Idle => Some(station::at(self.current, e)?),
            Activity::Build | Activity::Gather if bake.find("build").is_some() => None,
            _ => return None,
        };
        // The host cleared the path, but the displayed body may still be
        // taking its last step. Don't lower the axe until it has landed.
        if approaching(distance, self.dt) {
            return bake.find("walk");
        }
        if let Some(post) = post {
            return bake.find(post.clip);
        }
        let touch = self.touch(e)?;
        if touch.remote {
            return Some(bake.clip("idle"));
        }
        // Plant the furrow by hand. The construction command also covers
        // walkable crops, where a raised masonry hammer hits empty air.
        if touch.planting {
            bake.find("forage")
        } else {
            None
        }
    }
}

fn approaching(distance: f32, dt: f32) -> bool {
    dt > 0. && distance > 0.24 * dt
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_full_step_is_not_a_stroke_but_jitter_can_settle() {
        for dt in [1. / 30., 1. / 60., 1. / 144.] {
            assert!(approaching(dt * 1.35, dt));
            assert!(!approaching(dt * 0.04, dt));
        }
        assert!(!approaching(0.1, 0.));
    }

    #[test]
    fn leaving_a_job_drops_its_tool_without_shortening_a_grazing_loop() {
        let mut bake = VatBake::read(
            r#"{
            "clips":[{"name":"gather","firstFrame":0,"frameCount":2,"durationSeconds":1}],
            "primitives":[],"bounds":{"min":[0,0,0],"max":[1,1,1]},
            "frames":2,"fps":1,"atlas":{"width":1}
        }"#,
        )
        .expect("minimal clip");
        assert!(!releasing(&bake, 0));
        bake.clip_names
            .extend(["build", "mine", "forage", "idle", "walk", "attack"].map(String::from));
        for i in 0..7 {
            assert_eq!(releasing(&bake, i), i < 4);
        }
        assert_eq!(tool(Activity::Move, Some(VillagerRole::Builder)), None);
        assert_eq!(
            tool(Activity::Build, Some(VillagerRole::Lumberjack)),
            Some("build")
        );
    }
}
