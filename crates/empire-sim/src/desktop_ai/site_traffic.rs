//! Shared siting advice, not a new restriction on a player's building orders.
//! Keep foundations off our own livestock and field army. Count only disclosed threats.
use super::economy::CityView;
use crate::engine::PlayerView;

#[derive(Default)]
pub(super) struct Traffic {
    pub occupied: Vec<(i32, i32)>,
    raiders: Vec<(i32, i32)>,
    crews: Vec<(i32, i32)>,
}

impl Traffic {
    pub fn observe(view: &PlayerView, city: Option<&CityView>) -> Self {
        let tile =
            |e: &crate::engine::VisibleEntityView| (e.x.div_euclid(1000), e.y.div_euclid(1000));
        let mut traffic = Self::default();
        let herd = city
            .and_then(|c| c.rules.as_ref())
            .and_then(|r| r.herd.as_ref());
        for e in view
            .own_entities
            .iter()
            .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none())
        {
            let livestock =
                herd.is_some_and(|h| h.pastures.iter().any(|p| p.livestock_def_id == e.def_id));
            let unit = view
                .resolved_defs
                .get(&e.def_id)
                .filter(|d| d.kind == empire_contracts::generated::EntityKind::Unit);
            if livestock || unit.is_some_and(|d| d.tags.iter().any(|t| t == "military")) {
                traffic.occupied.push(tile(e));
            } else if unit.is_some_and(|d| d.tags.iter().any(|t| t == "villager")) {
                traffic.crews.push(tile(e));
            }
        }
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
fn even_a_crowded_back_street_is_safer_than_rebuilding_under_raid() {
    let traffic = Traffic {
        raiders: vec![(9, 7)],
        crews: vec![(29, 14), (28, 14)],
        occupied: vec![(22, 9), (23, 9), (24, 9)],
    };
    assert!(traffic.penalty(10, 7, 3, 3) > traffic.penalty(22, 10, 3, 3));
    assert_eq!(traffic.penalty(18, 20, 3, 3), 0);
    assert!(traffic.penalty(28, 13, 2, 2) > traffic.penalty(28, 15, 2, 2));
    assert_eq!(traffic.penalty(28, 15, 2, 2), 0);
}
