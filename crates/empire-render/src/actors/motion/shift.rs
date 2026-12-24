//! A workstation is not a gather command. A resident can be idle in the
//! movement view while producing a batch. Use only the local seat's job.
use super::{DesktopEntityActivity, EntityView, Frame};
use bevy::prelude::*;
use empire_contracts::generated::{ResidentState, ResourceType};

impl Frame<'_> {
    pub(super) fn workstation(&self, e: &EntityView) -> Option<(&'static str, Quat)> {
        if e.activity != DesktopEntityActivity::Idle || e.carrying.is_some() {
            return None;
        }
        let city = &self.current.city_entities;
        let person = city.get(&e.id)?;
        if person.resident_state != Some(ResidentState::Working) || person.blocked || person.away {
            return None;
        }
        let id = person.job?;
        let job = city.get(&id)?;
        if job.stop_reason.is_some() {
            return None;
        }
        let rows = &self.current.entities;
        let site = &rows[rows.binary_search_by_key(&id, |v| v.id).ok()?];
        let delta = Vec2::new((site.x - e.x) as f32, (site.y - e.y) as f32);
        let limit = site.radius_milli as f32 + 940.;
        if delta.abs().max_element() > limit || delta.length_squared() < 1. {
            return None;
        }
        let work = match job.defaults?.resource {
            ResourceType::Wood => "gather",
            ResourceType::Gold | ResourceType::Stone => "mine",
            ResourceType::Food => "forage",
        };
        Some((work, Quat::from_rotation_y(delta.x.atan2(delta.y))))
    }
}
