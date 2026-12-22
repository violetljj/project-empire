//! Shared siting advice, not a new restriction on a player's building orders.
//! Keep foundations off our own livestock and field army. Count only disclosed threats.
use super::economy::CityView;
use crate::engine::PlayerView;
use empire_contracts::generated::EntityDef;

#[derive(Default)]
pub(super) struct Traffic {
    pub occupied: Vec<(i32, i32)>,
    raiders: Vec<(i32, i32)>,
    crews: Vec<(i32, i32)>,
    cover: Vec<(i32, i32)>,
}

impl Traffic {
    pub fn observe(view: &PlayerView, city: Option<&CityView>) -> Self {
        let tile =
            |e: &crate::engine::VisibleEntityView| (e.x.div_euclid(1000), e.y.div_euclid(1000));
        let mut contact = super::observed_def(view);
        let mut armed = |e: &&crate::engine::VisibleEntityView| {
            e.hp > 0
                && e.garrisoned_in_id.is_none()
                && contact(&e.def_id).is_some_and(|d| {
                    d.tags.iter().any(|t| t == "military")
                        && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                })
        };
        let mut traffic = Self::default();
        traffic
            .raiders
            .extend(view.visible_enemies.iter().filter(&mut armed).map(tile));
        if traffic.raiders.len() >= 2 {
            traffic.cover.extend(
                view.own_entities
                    .iter()
                    .chain(&view.allied_entities)
                    .filter(armed)
                    .map(tile),
            );
        }
        let herd = city
            .and_then(|c| c.rules.as_ref())
            .and_then(|r| r.herd.as_ref());
        let mut resolve = super::observed_def(view);
        for e in view
            .own_entities
            .iter()
            .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none())
        {
            let livestock =
                herd.is_some_and(|h| h.pastures.iter().any(|p| p.livestock_def_id == e.def_id));
            let unit = resolve(&e.def_id)
                .filter(|d| d.kind == empire_contracts::generated::EntityKind::Unit);
            let military = unit.is_some_and(|d| d.tags.iter().any(|t| t == "military"));
            if livestock || military {
                traffic.occupied.push(tile(e));
            } else if unit.is_some_and(|d| d.tags.iter().any(|t| t == "villager")) {
                traffic.crews.push(tile(e));
            }
        }
        traffic
    }

    // The only link for a railway or well may be under active attack.
    // Building the same foundation again every few seconds feeds both
    // workers and materials to the raiders. A lone scout cannot impose a
    // blockade; retake the yard and it is usable on the next city beat.
    pub fn outnumbered(&self, def: &EntityDef, x: i32, y: i32, w: i32, h: i32) -> bool {
        self.raiders.len() >= 2
            && !def.tags.iter().any(|t| {
                matches!(
                    t.as_str(),
                    "defense" | "tower" | "wall" | "gate" | "bridge" | "town_center" | "landmark"
                )
            })
            && self.lost_ground(x, y, w, h)
    }

    fn lost_ground(&self, x: i32, y: i32, w: i32, h: i32) -> bool {
        if self.raiders.len() < 2 {
            return false;
        }
        let gap = |&(a, b): &(i32, i32)| {
            let dx = i64::from(a - a.clamp(x, x + w - 1));
            let dy = i64::from(b - b.clamp(y, y + h - 1));
            dx * dx + dy * dy
        };
        let danger = self.raiders.iter().filter(|p| gap(p) <= 25).count();
        danger >= 2
            && self
                .cover
                .iter()
                .filter(|p| gap(p) <= 36)
                .take(danger)
                .count()
                < danger
    }

    // A crowded rim slows builders. Prefer the other side of town to
    // immediately replacing a destroyed foundation under enemy cavalry.
    pub fn penalty(&self, x: i32, y: i32, w: i32, h: i32) -> u8 {
        let exposed = self.raiders.iter().any(|&(a, b)| {
            let dx = a - a.clamp(x, x + w - 1);
            let dy = b - b.clamp(y, y + h - 1);
            dx * dx + dy * dy <= 25
        });
        let crowded = self
            .occupied
            .iter()
            .filter(|&&(a, b)| (x - 1..=x + w).contains(&a) && (y - 1..=y + h).contains(&b))
            .take(4)
            .count();
        // Two people using the same work dock can otherwise be sealed in
        // together. The street beside them is still a perfectly good plot.
        // Prefer another site without turning commuters into permanent walls.
        let covers_crew = self
            .crews
            .iter()
            .any(|&(a, b)| (x..x + w).contains(&a) && (y..y + h).contains(&b));
        u8::from(exposed) * 8 + if covers_crew { 5 } else { crowded as u8 }
    }
}

#[test]
fn a_raid_closes_only_the_lost_yard_until_relief_returns() {
    let mut traffic = Traffic {
        raiders: vec![(9, 7), (20, 8)],
        ..Traffic::default()
    };
    assert!(!traffic.lost_ground(10, 7, 3, 3));
    traffic.raiders[1] = (17, 8);
    assert!(traffic.lost_ground(10, 7, 3, 3));
    assert!(!traffic.lost_ground(25, 23, 3, 3));
    traffic.cover.extend([(12, 3), (10, 16)]);
    assert!(traffic.lost_ground(10, 7, 3, 3));
    traffic.cover[1] = (10, 15);
    assert!(!traffic.lost_ground(10, 7, 3, 3));
}

#[test]
fn even_a_crowded_back_street_is_safer_than_rebuilding_under_raid() {
    let traffic = Traffic {
        raiders: vec![(9, 7)],
        crews: vec![(29, 14), (28, 14)],
        occupied: vec![(22, 9), (23, 9), (24, 9)],
        ..Traffic::default()
    };
    assert!(traffic.penalty(10, 7, 3, 3) > traffic.penalty(22, 10, 3, 3));
    assert_eq!(traffic.penalty(18, 20, 3, 3), 0);
    assert!(traffic.penalty(28, 13, 2, 2) > traffic.penalty(28, 15, 2, 2));
    assert_eq!(traffic.penalty(28, 15, 2, 2), 0);
}
