//! A newly stamped obstacle lets its former occupants walk out. Do not build
//! walls around them while they do. This only gates the first visual lift.
use super::ActorMark;
use bevy::prelude::*;
use std::cell::OnceCell;

const MAX_WAIT: f32 = 2.5;
const MARGIN: f32 = 0.20;

pub(super) enum Clearance {
    Survey,
    Waiting { leaving: Vec<Entity>, elapsed: f32 },
    Clear,
}

// One short-lived index shared by all plots founded in this frame. Only
// the IDs actually inside each foundation survive to the following frames.
pub(super) struct Survey(Vec<(Entity, Vec2)>);

#[derive(Clone, Copy)]
pub(super) struct Foundation {
    half: Vec2,
    across: Option<Vec2>,
}

impl Foundation {
    pub(super) fn new(local: Vec2, front: Vec2, through: bool) -> Self {
        Self {
            half: front.abs() * local.y + front.perp().abs() * local.x,
            across: through.then_some(front.perp()),
        }
    }

    fn inside(self, delta: Vec2) -> bool {
        // A cart in either lane is already clear, even at the kerb. Apply
        // the torso margin only to the *outside* of the two stall strips.
        if self.across.is_some_and(|axis| axis.dot(delta).abs() < 1.) {
            return false;
        }
        (delta.abs() - self.half).max(Vec2::ZERO).length_squared() < MARGIN * MARGIN
    }
}

impl Survey {
    fn occupants(&self, centre: Vec2, lot: Foundation) -> Vec<Entity> {
        let lo = self
            .0
            .partition_point(|(_, p)| p.x < centre.x - lot.half.x - MARGIN);
        self.0[lo..]
            .iter()
            .take_while(|(_, p)| p.x <= centre.x + lot.half.x + MARGIN)
            .filter(|(_, p)| lot.inside(*p - centre))
            .map(|&(id, _)| id)
            .collect()
    }
}

impl Clearance {
    pub(super) fn new(permille: i32) -> Self {
        // A packed camp or a site scouted halfway through must not rewind.
        if permille < 140 {
            Self::Survey
        } else {
            Self::Clear
        }
    }

    pub(super) fn hold(
        &mut self,
        centre: Vec2,
        lot: Foundation,
        dt: f32,
        survey: &OnceCell<Survey>,
        actors: &Query<(Entity, &ActorMark, &Transform)>,
    ) -> bool {
        if matches!(self, Self::Survey) {
            let index = survey.get_or_init(|| {
                let mut units: Vec<_> = actors
                    .iter()
                    .filter(|(_, mark, _)| mark.unit && mark.hp > 0)
                    .map(|(id, _, at)| (id, at.translation.xz()))
                    .collect();
                units.sort_unstable_by(|a, b| a.1.x.total_cmp(&b.1.x));
                Survey(units)
            });
            *self = Self::Waiting {
                leaving: index.occupants(centre, lot),
                elapsed: 0.,
            };
        }
        self.advance(dt, |id| {
            actors.get(id).is_ok_and(|(_, mark, at)| {
                mark.hp > 0 && lot.inside(at.translation.xz() - centre)
            })
        })
    }

    fn advance(&mut self, dt: f32, mut remains: impl FnMut(Entity) -> bool) -> bool {
        let Self::Waiting { leaving, elapsed } = self else {
            return false;
        };
        leaving.retain(|&id| remains(id));
        *elapsed += dt;
        if leaving.is_empty() || *elapsed >= MAX_WAIT {
            *self = Self::Clear;
            return false;
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_original_occupants_can_delay_the_first_course() {
        let id = Entity::PLACEHOLDER;
        let index = Survey(vec![
            (id, Vec2::new(-2., 0.)),
            (id, Vec2::new(0.5, 0.5)),
            (id, Vec2::new(1.16, 1.16)),
            (id, Vec2::new(1.28, 0.)),
        ]);
        let lot = Foundation::new(Vec2::new(2., 1.5), Vec2::Y, false);
        assert!(lot.inside(Vec2::new(1.9, 1.)));
        assert!(!lot.inside(Vec2::new(1., 1.9)));
        let leaving = index.occupants(Vec2::ZERO, Foundation::new(Vec2::ONE, Vec2::Y, false));
        assert_eq!(leaving, vec![id]);
        let mut gate = Clearance::Waiting {
            leaving,
            elapsed: 0.,
        };
        assert!(gate.advance(0.1, |_| true));
        assert!(!gate.advance(0.1, |_| false));
        assert!(!gate.advance(0.1, |_| panic!("a later passer-by cannot rewind the site")));
        assert!(matches!(Clearance::new(500), Clearance::Clear));
    }

    #[test]
    fn carts_in_the_rotated_market_road_do_not_hold_up_either_shop() {
        let centre = Vec2::new(14., 9.);
        let stall = Entity::from_raw_u32(5).unwrap();
        let cart = Entity::from_raw_u32(6).unwrap();
        for front in [Vec2::Y, Vec2::X, Vec2::NEG_Y, Vec2::NEG_X] {
            let across = front.perp();
            let lot = Foundation::new(Vec2::new(2., 1.5), front, true);
            let mut index = Survey(vec![
                (cart, centre + front * 1.3 + across * 0.99),
                (stall, centre - across * 1.4),
            ]);
            index.0.sort_unstable_by(|a, b| a.1.x.total_cmp(&b.1.x));
            let leaving = index.occupants(centre, lot);
            assert_eq!(leaving, vec![stall]);
            assert!(lot.inside(across * 1.4));
            assert!(!lot.inside(front * 1.9 + across * 1.4));
            let mut gate = Clearance::Waiting { leaving, elapsed: 0. };
            assert!(!gate.advance(0.1, |_| lot.inside(-across * 0.99)));
        }
    }

    #[test]
    fn stranded_unit_cannot_stop_construction() {
        let mut gate = Clearance::Waiting {
            leaving: vec![Entity::PLACEHOLDER],
            elapsed: 0.,
        };
        assert!(gate.advance(1., |_| true));
        assert!(!gate.advance(MAX_WAIT - 1., |_| true));
        assert!(matches!(gate, Clearance::Clear));
    }
}
