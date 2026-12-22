//! Native-only visual feedback. Keep hovered enemy identity, flags and
//! withdrawals constrained to what this seat actually sees.
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_contracts::generated::{
    CombatStance, EntityActionState, EntityKind, RegimentState, SIM_TPS,
};
use empire_host::{
    input::{
        BuildPreview,
        placement::{BuildIssue, Site},
        routes::{Access, KnownGround, line_slots, ore_quote, plot_access, selected_ore},
    },
    runner::WorldView,
};
use empire_input::FieldContext;
use serde_json::{Value, json};

#[derive(Default)]
pub(super) struct Field {
    pub(super) input: Option<FieldContext>,
    pub(super) active: Option<bool>,
    pub(super) last: String,
    pub(super) line: Option<(Vec2, Vec2)>,
    pub(super) line_checked: Option<Instant>,
    placing: Option<String>,
    sites: Vec<(Site, Option<BuildIssue>)>,
    sampled: Option<Instant>,
    plot: String,
}

impl Field {
    pub(super) fn placement(
        &mut self,
        frame: &WorldView,
        placing: Option<&str>,
        sites: &[BuildPreview],
        now: Instant,
        send: impl FnOnce(&str) -> bool,
    ) {
        let same = placing == self.placing.as_deref()
            && sites.len() == self.sites.len()
            && self
                .sites
                .iter()
                .zip(sites)
                .all(|(old, p)| *old == (p.site, p.issue));
        if same
            && (placing.is_none()
                || self
                    .sampled
                    .is_some_and(|last| now.duration_since(last) < Duration::from_millis(250)))
        {
            return;
        }
        let site = sites.first().map(|p| p.site);
        let point = site.map(|s| (s.tile.as_vec2() + s.size.as_vec2() * 0.5).to_array());
        let tags = placing
            .and_then(|id| frame.player_view.as_ref()?.resolved_defs.get(id))
            .map_or(&[][..], |def| def.tags.as_slice());
        let advice = placing.and_then(|id| plot_access(frame, id, sites));
        let ore = placing
            .zip(site)
            .and_then(|(def, at)| ore_quote(frame, def, at));
        let issue = sites.first().and_then(|p| p.issue).map(|why| match why {
            BuildIssue::Blocked => "blocked",
            BuildIssue::Cliff => "cliff",
            BuildIssue::OutsideInfluence => "outside",
            BuildIssue::Funds => "funds",
        });
        let message = json!({"type":"placement","building":placing,"issue":issue,
            "point":point,"size":site.map(|s|s.size.to_array()),"tags":tags,"ore":ore,
            "risk":advice.map(|a|json!({"arcade":a.arcade,"blocked":a.blocked.len(),"narrow":a.narrow.len()}))
        }).to_string();
        if message == self.plot || send(&message) {
            self.placing = placing.map(str::to_owned);
            self.sites.clear();
            self.sites.extend(sites.iter().map(|p| (p.site, p.issue)));
            self.sampled = Some(now);
            self.plot = message;
        }
    }
}

/// Moving between soldiers in the same company costs no extra HUD snapshot.
/// Loose units, unlike companies, must not share a single "absent" ID.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum ForecastKey {
    Company(i32),
    Loose(u32),
}

/// An enemy name is available only in the viewer's live sight.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Encounter<'a> {
    pub(super) key: ForecastKey,
    name: Option<&'a str>,
}

impl Encounter<'_> {
    fn company_id(self) -> i32 {
        match self.key {
            ForecastKey::Company(id) => id,
            ForecastKey::Loose(_) => -1,
        }
    }
}

pub(super) fn encounter<'a>(
    frame: &'a WorldView,
    selected: &[u32],
    hovered: Option<u32>,
) -> Option<Encounter<'a>> {
    let id = hovered?;
    let seat = frame.player_view.as_deref()?;
    let index = seat
        .visible_enemies
        .binary_search_by_key(&id, |e| e.id)
        .ok()?;
    let foe = &seat.visible_enemies[index];
    let target = seat.resolved_defs.get(&foe.def_id);
    if foe.hp <= 0
        || foe.action == EntityActionState::Dead
        || (foe.regiment_id.is_none()
            && !target.is_some_and(|def| {
                def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "military")
            }))
    {
        return None;
    }
    selected
        .iter()
        .any(|id| {
            seat.own_entities
                .binary_search_by_key(id, |e| e.id)
                .ok()
                .and_then(|i| seat.resolved_defs.get(&seat.own_entities[i].def_id))
                .is_some_and(|def| {
                    def.kind == EntityKind::Unit && def.tags.iter().any(|t| t == "military")
                })
        })
        .then(|| Encounter {
            key: foe
                .regiment_id
                .map_or(ForecastKey::Loose(id), ForecastKey::Company),
            name: frame.observed_unit_name(id),
        })
}

/// A printed crossing appears only after the viewer found its centre.
/// Do not expose the unrevealed other bank, route endpoints, or map IDs.
fn bridges(frame: &WorldView) -> Vec<Value> {
    let Some((seat, map)) = frame.player_view.as_ref().zip(frame.native_map.as_ref()) else {
        return vec![];
    };
    map.bridges
        .iter()
        .flatten()
        .filter_map(|b| {
            let x = (b.start_tile_x + b.end_tile_x).div_euclid(2);
            let y = (b.start_tile_y + b.end_tile_y).div_euclid(2);
            seat.is_explored(x, y)
                .then(|| json!({"x":x,"y":y,"style":b.style}))
        })
        .collect()
}

fn withdrawal(frame: &WorldView, projection: Option<(&Camera, &GlobalTransform)>) -> Option<Value> {
    let seat = frame.player_view.as_ref()?;
    let (&id, cue) = frame
        .withdrawal
        .iter()
        .min_by_key(|(id, c)| (c.remaining_ticks.unwrap_or(u32::MAX), **id))?;
    let group = seat.regiments.iter().find(|r| r.id == id)?;
    let x = group.center.x as f32 / 1000.;
    let y = group.center.y as f32 / 1000.;
    let dir = projection.and_then(|(camera, pose)| {
        let start = Vec3::new(x, 0., y);
        let end = start + Vec3::new(cue.rear.0 as f32, 0., cue.rear.1 as f32) / 1000.;
        let d = camera.world_to_viewport(pose, end).ok()?
            - camera.world_to_viewport(pose, start).ok()?;
        (d.length_squared() > 1e-5).then(|| (d.y.atan2(d.x).to_degrees() / 45.).round() as i32)
    });
    let name = seat
        .resolved_defs
        .get(&group.def_id)
        .map_or("编队", |d| d.display_name.as_str());
    Some(json!({"id":id,"name":name,"x":x,"y":y,"dir":dir,
        "troops":group.members.len(),"full":group.size,"pick":true,
        "tenths":cue.remaining_ticks.map(|t|t.saturating_mul(10).div_ceil(SIM_TPS)),
        "withdrawing":cue.withdrawing,"distance":cue.remaining_milli,"threats":frame.withdrawal.len()
    }))
}

// Count the crosses painted on intended ranks, not theoretical path
// failures. A rear rank can overlap the river even with a clear front.
fn line_warning(
    frame: &WorldView,
    selected: &[u32],
    line: Option<(Vec2, Vec2)>,
) -> (bool, Option<[usize; 2]>) {
    let Some((a, b)) = line else {
        return (false, None);
    };
    let Some(ground) = KnownGround::new(frame) else {
        return (false, None);
    };
    let ground = ground.for_selection(selected);
    let slots = line_slots(frame, selected, a, b);
    let blocked = slots
        .iter()
        .filter(|&&(id, p)| {
            frame
                .entities
                .binary_search_by_key(&id, |e| e.id)
                .is_ok_and(|i| {
                    let size = frame.entities[i].radius_milli as f32 / 1000.;
                    ground.access(p, size) == Access::Blocked
                })
        })
        .count();
    (
        ground.crosses_visible_obstacle(a, b),
        (blocked > 0).then_some([blocked, slots.len()]),
    )
}

pub(super) fn wire(
    frame: &WorldView,
    selected: &[u32],
    foe: Option<Encounter<'_>>,
    keys: FieldContext,
    projection: Option<(&Camera, &GlobalTransform)>,
    line: Option<(Vec2, Vec2)>,
    app_active: bool,
) -> String {
    let (crosses_barrier, blocked_slots) = line_warning(frame, selected, line);
    let mut counts = [0usize; 4];
    let mut queued = 0;
    let mut maximum = 0;
    let mut guarding = 0;
    let mut pursuing = false;
    let mut camps = Vec::new();
    let mut safe_tail = None;
    let mut mixed_tail = false;
    let mut mixed = false;
    let mut first = None;
    let mut our_name = None;
    let mut march = Vec::new();
    if let Some(seat) = frame.player_view.as_ref() {
        for id in selected {
            let Ok(i) = seat.own_entities.binary_search_by_key(id, |e| e.id) else {
                continue;
            };
            let unit = &seat.own_entities[i];
            let Some(def) = seat.resolved_defs.get(&unit.def_id) else {
                continue;
            };
            if def.kind != EntityKind::Unit {
                continue;
            }
            mixed |= *first.get_or_insert(unit.regiment_id) != unit.regiment_id;
            if foe.is_some() {
                let name = def.display_name.as_str();
                mixed |= *our_name.get_or_insert(name) != name;
            }
            if def.tags.iter().any(|t| t == "military")
                && def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
            {
                let index = match unit.stance {
                    CombatStance::StandGround => 0,
                    CombatStance::Aggressive => 1,
                    CombatStance::Defensive => 2,
                    CombatStance::NoAttack => 3,
                };
                counts[index] += 1;
            }
            guarding += usize::from(unit.guard_target_id.is_some());
            // A chase is not merely "aggressive". Both the moving
            // pursuer's target and the routed formation must be visible.
            if !pursuing
                && unit.action == EntityActionState::Moving
                && let Some(target) = unit.target_entity_id
                && let Ok(j) = seat.visible_enemies.binary_search_by_key(&target, |e| e.id)
                && let Some(group) = seat.visible_enemies[j].regiment_id
            {
                pursuing = seat.regiments.iter().any(|r| {
                    r.id == group
                        && matches!(r.state, RegimentState::Withdrawing | RegimentState::Routing)
                });
            }
            // One representative ground order, never a pathfinder trace.
            if march.is_empty()
                && let Some(route) = frame.routes.get(id).filter(|r| r.has_current)
            {
                march.push([unit.x as f32 / 1000., unit.y as f32 / 1000.]);
                march.extend(route.points.iter().map(|p| p.to_array()));
            }
            if let Some(route) = frame.routes.get(id).filter(|r| r.queued != 0) {
                if queued == 0 {
                    safe_tail = route.tail
                }
                mixed_tail |= route.tail != safe_tail;
                maximum = maximum.max(route.queued);
                queued += 1;
            }
        }
        for (id, hint) in &frame.reinforcement_hints {
            if let Some(site) = hint.camp
                && let Some(regiment) = seat.regiments.iter().find(|r| r.id == *id)
                && regiment
                    .members
                    .iter()
                    .any(|m| selected.binary_search(&(*m as u32)).is_ok())
                && let Ok(i) = seat.own_entities.binary_search_by_key(&site, |e| e.id)
            {
                let camp = &seat.own_entities[i];
                camps.push(json!({"id":id,"x":camp.x as f32/1000.,"y":camp.y as f32/1000.}));
            }
        }
    }
    let mut warnings = frame
        .regions
        .iter()
        .flatten()
        .filter(|flag| {
            flag.capture
                .as_ref()
                .is_some_and(|c| c.trade_guarded == Some(true))
                && frame.flag_guard_ids.get(&flag.id).is_some_and(|ids| {
                    !ids.is_empty() && ids.iter().all(|id| selected.binary_search(id).is_ok())
                })
        })
        .map(|flag| flag.name.as_str());
    let guard = warnings.next();
    let guard_also: Vec<_> = warnings.collect();
    json!({"type":"field_input","appActive":app_active,"tab":keys.tab,"subgroup":keys.subgroup,"target":keys.target,"crossesBarrier":crosses_barrier,
        "blockedSlots":blocked_slots,"back":keys.can_return,"counts":counts,"guard":guard,"guardAlso":guard_also,
        "guarding":guarding,"pursuing":pursuing,"wildGuard":keys.wild_guard,
        "queue":{"units":queued,"longest":maximum,
            "tail":safe_tail.filter(|_|!mixed_tail).map(|p|p.to_array()),"mixed":mixed_tail},
        "receipt":keys.receipt.map(|r| json!({"seq":r.seq,"phase":r.phase,"count":r.count})),
        "crisis":withdrawal(frame,projection),"camps":camps,"ore":selected_ore(frame,selected),
        "foe":foe.map(Encounter::company_id),"mixed":mixed,"company":first.flatten(),
        "enemyName":foe.and_then(|f|f.name),"ourName":our_name.filter(|_|!mixed),
        "bridges":bridges(frame),"march":march
    })
    .to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_preview_tracks_the_rotated_center_retries_failed_delivery_and_deduplicates() {
        let frame = WorldView::default();
        let mut field = Field::default();
        let now = Instant::now();
        let site = |x| BuildPreview {
            site: Site::new(IVec2::new(x, 20), IVec2::new(3, 4)),
            issue: None,
        };
        field.placement(&frame, Some("market"), &[site(10)], now, |_| false);
        assert!(field.plot.is_empty());
        field.placement(&frame, Some("market"), &[site(10)], now, |_| true);
        let read = |field: &Field| serde_json::from_str::<Value>(&field.plot).unwrap();
        assert_eq!(read(&field)["point"], json!([11.5, 22.]));
        assert_eq!(read(&field)["size"], json!([3, 4]));
        field.placement(&frame, Some("market"), &[site(10)], now, |_| {
            panic!("unchanged plot")
        });
        field.placement(&frame, Some("market"), &[site(11)], now, |_| true);
        assert_eq!(read(&field)["point"], json!([12.5, 22.]));
        field.placement(&frame, None, &[], now, |_| true);
        assert!(read(&field)["point"].is_null() && read(&field)["building"].is_null());
    }

    #[test]
    fn a_missing_seat_does_not_expose_troops_or_hover_details() {
        let frame = WorldView::default();
        let foe = encounter(&frame, &[3, 4], Some(12));
        assert_eq!(foe, None);
        let state: Value = serde_json::from_str(&wire(
            &frame,
            &[3, 4],
            foe,
            FieldContext::default(),
            None,
            Some((Vec2::ZERO, Vec2::X)),
            false,
        ))
        .unwrap();
        assert_eq!(state["appActive"], false);
        assert_eq!(state["crossesBarrier"], false);
        assert!(state["blockedSlots"].is_null());
        assert_eq!(state["counts"], json!([0, 0, 0, 0]));
        assert!(state["guard"].is_null());
        assert_eq!(state["guardAlso"], json!([]));
        assert!(state["foe"].is_null() && state["crisis"].is_null());
        assert!(state["ourName"].is_null() && state["enemyName"].is_null());
        assert_eq!(state["camps"], json!([]));
        assert_eq!(state["queue"]["units"], 0);
    }
}
