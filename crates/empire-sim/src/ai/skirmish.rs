use super::*;
use crate::ai::primary_weapon;

impl UnitMicro {
    pub fn skirmish(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        group: &[&VisibleEntityView],
    ) {
        if frame.rules.micro_depth == 0 {
            return;
        }
        for &unit in group {
            if !budget.available(unit.id) {
                continue;
            }
            let def = frame.definition(unit);
            let last = self.orders.get(&unit.id);
            let valuable = def.is_some_and(|def| has_tag(def, "cavalry") || has_tag(def, "hero"));
            let (hp, max_hp) = (i64::from(unit.hp), i64::from(unit.max_hp));
            let recovering = last.is_some_and(|o| o.key == "recover") && hp * 3 < max_hp * 2;
            if let Some(home) = frame.home
                && valuable
                && (hp * 4 < max_hp || recovering)
            {
                let medic = if frame.rules.micro_depth >= 2 {
                    Self::nearby_medic(frame, unit)
                } else {
                    None
                };
                let shelter = medic.unwrap_or(home);
                if distance_sq(unit, shelter) > square(if medic.is_some() { 3600 } else { 5500 })
                    || unit.action == Action::Attacking
                {
                    self.move_units(
                        frame,
                        budget,
                        &[unit],
                        MarchOrder {
                            key: if medic.is_some() {
                                "recover"
                            } else {
                                "withdraw"
                            },
                            target: &position(shelter),
                            assault: false,
                            formation: FormationType::Line,
                            interval: combat_interval(frame.rules),
                        },
                    );
                }
                budget.hold(&[unit.id]);
                continue;
            }
            let Some(weapon) = def
                .and_then(primary_weapon)
                .filter(|w| w.max_range_milli >= 2500)
            else {
                continue;
            };
            let ago = |o: &IssuedOrder| i64::from(frame.view.tick) - i64::from(o.tick);
            if last.is_some_and(|o| {
                o.key == "kite" && ago(o) < i64::from(25.min(weapon.reload_ticks - 1))
            }) {
                budget.hold(&[unit.id]);
                continue;
            }
            if unit.action != Action::Attacking {
                continue;
            }
            let Some(pursuer) = frame
                .enemies
                .nearest(
                    &position(unit),
                    Some(weapon.max_range_milli + 600),
                    |enemy| {
                        frame
                            .enemy_definition(enemy)
                            .is_some_and(|d| d.kind == EntityKind::Unit && d.combat.is_some())
                    },
                    |a, b| a.id < b.id,
                )
                .copied()
            else {
                continue;
            };
            let reach = frame
                .enemy_definition(pursuer)
                .and_then(primary_weapon)
                .map_or(0, |w| w.max_range_milli);
            if reach + 1000 >= weapon.max_range_milli
                || distance_sq(unit, pursuer) > square(reach + 1600)
                || last
                    .is_some_and(|o| o.focus.is_some() && ago(o) < i64::from(weapon.reload_ticks))
            {
                continue;
            }
            let retreat = away(
                frame,
                unit,
                pursuer,
                3000.min(weapon.max_range_milli - reach),
            );
            self.move_units(
                frame,
                budget,
                &[unit],
                MarchOrder {
                    key: "kite",
                    target: &retreat,
                    assault: false,
                    formation: FormationType::Line,
                    interval: weapon.reload_ticks,
                },
            );
        }
    }
}
