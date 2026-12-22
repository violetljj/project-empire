use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, EntityKind, RegimentState, RegimentView, RegionView, Vec2i,
    WildlifeBehaviorDefTemperament,
};

use crate::engine::{PlayerView, VisibleEntityView};

pub(super) fn distance(a: &Vec2i, b: &Vec2i) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}

pub(super) fn point(actor: &VisibleEntityView) -> Vec2i {
    Vec2i {
        x: actor.x,
        y: actor.y,
    }
}

pub(super) fn capture(region: &RegionView) -> Vec2i {
    Vec2i {
        x: region.capture_tile.x * 1000 + 500,
        y: region.capture_tile.y * 1000 + 500,
    }
}

pub(super) struct District<'a> {
    pub region: &'a RegionView,
    pub center: Vec2i,
    pub ours: i32,
    pub enemies: i32,
    pub importance: usize,
}

pub(super) struct Battle<'a> {
    pub view: &'a PlayerView,
    pub own_regiments: Vec<RegimentView>,
    pub enemies: Vec<&'a RegimentView>,
    pub districts: Vec<District<'a>>,
    pub town: Option<&'a VisibleEntityView>,
    camps: std::cell::OnceCell<Vec<&'a VisibleEntityView>>,
}

impl<'a> Battle<'a> {
    pub(super) fn observe(view: &'a PlayerView) -> Self {
        let own: BTreeSet<_> = view
            .own_entities
            .iter()
            .filter_map(|e| e.regiment_id)
            .collect();
        let hostile: BTreeSet<_> = view
            .visible_enemies
            .iter()
            .filter_map(|e| e.regiment_id)
            .collect();
        let mut own_regiments: Vec<_> = view
            .regiments
            .iter()
            .filter(|group| own.contains(&group.id))
            .cloned()
            .collect();
        own_regiments.extend(spare_groups(view));
        own_regiments.sort_by_key(|group| group.id);
        let enemies: Vec<_> = view
            .regiments
            .iter()
            .filter(|group| hostile.contains(&group.id))
            .collect();
        let town = view.own_entities.iter().find(|e| {
            e.hp > 0
                && e.is_complete
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "town_center"))
        });
        let mut districts: Vec<_> = view
            .regions
            .iter()
            .flatten()
            .map(|region| District {
                region,
                center: capture(region),
                ours: 0,
                enemies: 0,
                importance: region.values.len(),
            })
            .collect();
        for regiment in &own_regiments {
            if let Some(index) = district_index(&districts, &regiment.center) {
                districts[index].ours += regiment.members.len() as i32;
            }
        }
        for actor in view.visible_enemies.iter().filter(|e| e.owner_id >= 0) {
            let military = view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
                def.kind == EntityKind::Unit
                    && def.combat.is_some()
                    && def.tags.iter().any(|tag| tag == "military")
            });
            if military && let Some(index) = district_index(&districts, &point(actor)) {
                districts[index].enemies += 1;
            }
        }
        Self {
            view,
            own_regiments,
            enemies,
            districts,
            town,
            camps: Default::default(),
        }
    }

    pub(super) fn camps(&self) -> &[&'a VisibleEntityView] {
        self.camps.get_or_init(|| {
            let view = self.view;
            let mut resolve = crate::desktop_ai::observed_def(view);
            view.visible_enemies
                .iter()
                .chain(&view.neutral_entities)
                .chain(view.other_resources())
                .filter(|actor| {
                    actor.owner_id < 0
                        && actor.hp > 0
                        && !actor.resource_felled
                        && view.is_visible(actor.x / 1000, actor.y / 1000)
                        && resolve(&actor.def_id).is_some_and(|def| {
                            def.wildlife_behavior.as_ref().is_some_and(|behavior| {
                                matches!(
                                    behavior.temperament,
                                    WildlifeBehaviorDefTemperament::Aggressive
                                        | WildlifeBehaviorDefTemperament::Retaliatory
                                )
                            }) || (def.kind == EntityKind::Building
                                && def
                                    .tags
                                    .iter()
                                    .any(|tag| tag == "outpost" || tag == "neutral_camp"))
                        })
                })
                .collect()
        })
    }

    pub(super) fn friendly(&self, region: &RegionView) -> bool {
        region
            .controller_player_id
            .or(region.owner_player_id)
            .is_some_and(|id| self.view.mutually_allied(id))
    }

    fn refuge(&self, district: &District) -> bool {
        self.friendly(district.region)
            && !district
                .region
                .capture
                .as_ref()
                .is_some_and(|c| c.contested)
    }

    /// Check only disclosed formations. This is a bearing check, not a second
    /// pathfinder: a flag beyond an enemy line is a poor withdrawal target.
    pub(super) fn clear_retreat(&self, from: &Vec2i, to: &Vec2i) -> bool {
        self.enemies.iter().all(|foe| {
            distance(to, &foe.center) > 5000_i64.pow(2) && !crosses_contact(from, to, &foe.center)
        })
    }

    pub(super) fn still_safe(&self, from: &Vec2i, target: &Vec2i) -> bool {
        (self.town.is_some_and(|town| point(town) == *target)
            || self
                .districts
                .iter()
                .any(|d| d.center == *target && self.refuge(d)))
            && self.clear_retreat(from, target)
    }

    pub(super) fn safe_post(&self, from: &Vec2i, threat: &Vec2i) -> Option<&District<'a>> {
        self.districts
            .iter()
            .filter(|d| self.refuge(d))
            .filter(|d| {
                // Once on the post, allow the formation to settle on either
                // side of its centre. Don't cycle through ever more distant flags.
                (distance(from, &d.center) <= 4000_i64.pow(2)
                    || distance(&d.center, threat) >= distance(from, threat))
                    && self.clear_retreat(from, &d.center)
            })
            .min_by_key(|d| (distance(from, &d.center), d.region.id.as_str()))
    }
}

fn crosses_contact(from: &Vec2i, to: &Vec2i, foe: &Vec2i) -> bool {
    let (dx, dy) = (i64::from(to.x - from.x), i64::from(to.y - from.y));
    let (ex, ey) = (i64::from(foe.x - from.x), i64::from(foe.y - from.y));
    let along = ex * dx + ey * dy;
    let length_sq = dx * dx + dy * dy;
    // A pursuer behind us must not veto a route *away* from it.
    along > 0
        && along < length_sq
        && i128::from(ex * dy - ey * dx).pow(2) < i128::from(length_sq) * 4000_i128.pow(2)
}

fn district_index(districts: &[District<'_>], at: &Vec2i) -> Option<usize> {
    districts
        .iter()
        .enumerate()
        .min_by_key(|(_, d)| (distance(at, &d.center), d.region.id.as_str()))
        .map(|(i, _)| i)
}

// Units with regiment metadata may arrive outside a roster. Pack them by doctrine,
// then give the same formation and tactical orders as a rostered regiment.
fn spare_groups(view: &PlayerView) -> Vec<RegimentView> {
    let mut pools: BTreeMap<&str, Vec<&VisibleEntityView>> = BTreeMap::new();
    for actor in &view.own_entities {
        if actor.hp > 0
            && actor.regiment_id.is_none()
            && actor.garrisoned_in_id.is_none()
            && view
                .resolved_defs
                .get(&actor.def_id)
                .is_some_and(|def| def.regiment.is_some() && def.archetype.is_some())
        {
            pools.entry(&actor.def_id).or_default().push(actor);
        }
    }
    let mut result = Vec::new();
    for (id, units) in pools {
        let def = &view.resolved_defs[id];
        let (Some(doctrine), Some(archetype)) = (&def.regiment, def.archetype) else {
            continue;
        };
        for group in units.chunks(doctrine.size.max(1) as usize) {
            let lead = group[0];
            let count = group.len() as i64;
            let sum = group.iter().fold((0_i64, 0_i64), |(x, y), e| {
                (x + i64::from(e.x), y + i64::from(e.y))
            });
            let state = if group
                .iter()
                .any(|e| e.action == EntityActionState::Attacking)
            {
                RegimentState::Engaged
            } else if group.iter().any(|e| e.action == EntityActionState::Moving) {
                RegimentState::Moving
            } else {
                RegimentState::Idle
            };
            result.push(RegimentView {
                id: -(lead.id as i32),
                def_id: id.into(),
                archetype,
                members: group.iter().map(|e| e.id as i32).collect(),
                size: doctrine.size,
                formation: doctrine.formation,
                stance: lead.stance,
                state,
                center: Vec2i {
                    x: (sum.0 / count) as i32,
                    y: (sum.1 / count) as i32,
                },
                facing: lead.facing_milli_deg,
            });
        }
    }
    result
}
