//! Shared siting advice, not a new restriction on a player's building orders.
//! Keep foundations off our own livestock and field army. Count only disclosed threats.
use super::economy::CityView;
use crate::engine::PlayerView;

#[derive(Default)]
pub(super) struct Traffic {
    pub occupied: Vec<(i32, i32)>,
    raiders: Vec<(i32, i32)>,
}

impl Traffic {
    pub fn observe(view: &PlayerView, city: Option<&CityView>) -> Self {
        let tile =
            |e: &crate::engine::VisibleEntityView| (e.x.div_euclid(1000), e.y.div_euclid(1000));
        let mut traffic = Self::default();
        let herd = city
            .and_then(|c| c.rules.as_ref())
            .and_then(|r| r.herd.as_ref());
        traffic.occupied.extend(
            view.own_entities
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.garrisoned_in_id.is_none()
                        && (herd.is_some_and(|h| {
                            h.pastures.iter().any(|p| p.livestock_def_id == e.def_id)
                        }) || view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                            d.kind == empire_contracts::generated::EntityKind::Unit
                                && d.tags.iter().any(|t| t == "military")
                        }))
                })
                .map(tile),
        );
        traffic.raiders.extend(
            view.visible_enemies
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.garrisoned_in_id.is_none()
                        && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                            d.tags.iter().any(|t| t == "military")
                                && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                        })
                })
                .map(tile),
        );
        traffic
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
        u8::from(exposed) * 8 + crowded as u8
    }
}

#[test]
fn even_a_crowded_back_street_is_safer_than_rebuilding_under_raid() {
    let traffic = Traffic {
        raiders: vec![(9, 7)],
        occupied: vec![(22, 9), (23, 9), (24, 9)],
    };
    assert!(traffic.penalty(10, 7, 3, 3) > traffic.penalty(22, 10, 3, 3));
    assert_eq!(traffic.penalty(18, 20, 3, 3), 0);
}
