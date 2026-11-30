use super::budget::can_afford;
use super::resource_priorities::{ceil_quotient, resource_parts};
use super::{MilitaryRankInput, effective_burst, has_tag, primary_weapon};
use empire_contracts::generated::{AgeId, EntityDef, WeaponDef};
use std::collections::BTreeMap;

pub(super) struct FieldRoles<'a, 'input> {
    input: &'input MilitaryRankInput<'a>,
    bows: BTreeMap<&'a str, (&'a EntityDef, i64)>,
    archers: i64,
    bow_line: bool,
    infantry_line: bool,
    heavy_horse: bool,
    mobile_targets: Vec<&'a EntityDef>,
    enemy_count: usize,
    back_line: bool,
    battery: bool,
    need_breach: bool,
}

pub(super) struct RoleScore {
    pub counter: bool,
    pub bonus: i64,
}

impl<'a, 'input> FieldRoles<'a, 'input> {
    pub fn new(input: &'input MilitaryRankInput<'a>, opponents: &[&'a EntityDef]) -> Self {
        let mut bows: BTreeMap<_, (&EntityDef, i64)> = BTreeMap::new();
        let mut archers = 0;
        for &enemy in opponents {
            if has_tag(enemy, "archer") && primary_weapon(enemy).is_some() {
                bows.entry(enemy.id.as_str()).or_insert((enemy, 0)).1 += 1;
                archers += 1;
            }
        }
        let infantry = opponents.iter().filter(|e| has_tag(e, "infantry")).count();
        Self {
            input,
            bows,
            archers,
            bow_line: archers >= 3 && archers * 2 >= opponents.len() as i64,
            infantry_line: infantry >= 3 && infantry * 2 >= opponents.len(),
            heavy_horse: opponents.iter().any(|e| has_tag(e, "heavy_cavalry")),
            mobile_targets: opponents
                .iter()
                .copied()
                .filter(|e| has_tag(e, "cavalry") || has_tag(e, "siege"))
                .collect(),
            enemy_count: opponents.len(),
            back_line: opponents
                .iter()
                .any(|e| has_tag(e, "monk") || has_tag(e, "siege")),
            battery: input.fortified || opponents.iter().any(|e| has_tag(e, "siege")),
            need_breach: input.siege_goal > 0 && !input.army.iter().any(|d| breaching_gun(d)),
        }
    }

    pub fn score(&self, unit: &EntityDef, weapon: &WeaponDef, fielded: i64) -> RoleScore {
        let rules = self.input.rules;
        let depth = rules.micro_depth;
        let pike = has_tag(unit, "anti_cavalry");
        let rider = has_tag(unit, "light_cavalry");
        let levy = unit.cost.as_ref().is_some_and(|p| p.gold == 0) && (pike || rider);
        let shield = has_tag(unit, "infantry")
            && unit
                .health
                .as_ref()
                .is_some_and(|h| h.armor_by_class.get("pierce").copied().unwrap_or(0) >= 4);
        let shield_value = if shield && self.bow_line && depth >= 2 {
            self.shield_value(unit, weapon)
        } else {
            0
        };
        let siege = has_tag(unit, "siege");
        let weapons = unit.combat.iter().flat_map(|c| &c.weapons);
        let bow = !siege && weapons.clone().any(|w| w.max_range_milli >= 8000);
        let volley = siege
            && has_tag(unit, "gunpowder")
            && weapons
                .clone()
                .any(|w| w.burst_count > 1 && w.max_range_milli > 2000);
        let mobile_hunter = weapon.max_range_milli >= 3000
            && has_tag(unit, "cavalry")
            && self.mobile_targets.len() * 2 >= self.enemy_count
            && self
                .mobile_targets
                .iter()
                .any(|target| hunts_mobile(unit, weapon, target));
        let counter = (levy && (pike && self.heavy_horse || rider && self.back_line))
            || shield && self.bow_line
            || mobile_hunter;
        let fire_support = bow && self.battery
            || volley
                && (self.bow_line || self.infantry_line || self.battery && self.enemy_count > 0);
        let funds = self.input.funds;
        let gold_tight = levy
            && matches!(self.input.age, AgeId::Castle | AgeId::Imperial)
            && unit.cost.as_ref().is_some_and(|price| {
                can_afford(funds, price)
                    && i64::from(funds.gold) < i64::from(price.food) + i64::from(price.wood)
                    && 3 * i64::from(funds.gold) < i64::from(funds.food) + i64::from(funds.wood)
            });
        let weight = i64::from(rules.counter_weight);
        let raw = shield_value
            + if self.need_breach && breaching_gun(unit) {
                35
            } else {
                0
            }
            + if counter { 28 + 5 * weight } else { 0 }
            + if gold_tight { 42 } else { 0 }
            + if fire_support { 28 + 3 * weight } else { 0 };
        let slots = (self.input.army.len() + 1)
            .div_ceil(if fire_support { 4 } else { 2 })
            .max(2) as i64;
        RoleScore {
            counter,
            bonus: raw * (slots - fielded).max(0) / slots,
        }
    }

    fn shield_value(&self, unit: &EntityDef, weapon: &WeaponDef) -> i64 {
        let (Some(health), Some(cost)) = (&unit.health, &unit.cost) else {
            return 0;
        };
        let mut value = 0;
        for &(bowman, count) in self.bows.values() {
            let Some(bow) = primary_weapon(bowman) else {
                continue;
            };
            let incoming = effective_burst(bowman, unit);
            let outgoing = effective_burst(unit, bowman);
            let volleys = ceil_quotient(i64::from(health.max_hp), incoming);
            value += count
                * (volleys * i64::from(bow.reload_ticks) * outgoing
                    / i64::from(weapon.reload_ticks));
        }
        let bill: i64 = resource_parts(cost).into_iter().sum();
        (1000 * value / (self.archers * bill * i64::from(unit.train_ticks)).max(1)).min(60)
    }
}

fn breaching_gun(def: &EntityDef) -> bool {
    has_tag(def, "siege")
        && def.combat.as_ref().is_some_and(|c| {
            c.weapons.iter().any(|w| {
                w.max_range_milli >= 8000
                    && w.damage_by_class.get("building").copied().unwrap_or(0) >= 100
            })
        })
}

fn hunts_mobile(unit: &EntityDef, weapon: &WeaponDef, target: &EntityDef) -> bool {
    let class = if has_tag(target, "siege") {
        "siege"
    } else {
        "cavalry"
    };
    let speed = |d: &EntityDef| d.locomotion.as_ref().map_or(0, |l| l.speed_milli_per_tick);
    target
        .health
        .as_ref()
        .and_then(|h| h.armor_by_class.get(class))
        .is_some_and(|armor| {
            weapon.damage_by_class.get(class).copied().unwrap_or(0) > *armor
                && speed(unit) >= speed(target)
        })
}
