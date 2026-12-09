use super::opening_plan::{OpeningCatalog, OpeningPlan};
use super::{OrderBudget, TacticalFrame, has_tag};
use empire_contracts::generated::{
    AgeDef, AgeId, EntityDef, EntityKind, ResourceBundle, ResourceType, SimCommand,
    SimCommandMarketTradeAction as Action,
};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct MarketExchange {
    next: u32,
}

pub(super) fn investment<'a>(
    frame: &TacticalFrame<'a>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    plan: &OpeningPlan<'_>,
) -> Option<&'a EntityDef> {
    let stock = budget.funds();
    if frame.rules.micro_depth < 1
        || frame.workers.is_empty()
        || stock.gold < 260
        || (plan.age_ready
            && frame.workers.len() >= plan.age_workers
            && plan.age.is_some_and(|a| budget.can_afford(&a.advance_cost)))
        || frame
            .own
            .items()
            .iter()
            .any(|e| frame.definition(e).is_some_and(|d| has_tag(d, "market")))
    {
        return None;
    }
    let transitioning = frame.view.age == AgeId::Dark
        && frame.own.items().iter().any(|e| {
            !e.is_complete
                && frame
                    .definition(e)
                    .is_some_and(|d| has_tag(d, "age_landmark"))
        });
    let eligible = |d: &&EntityDef| {
        has_tag(d, "market")
            && d.cost.is_some()
            && !config.disabled.contains(d.id.as_str())
            && !has_tag(d, "unique_building")
    };
    let market = if transitioning {
        frame.view.resolved_defs.values().find(eligible)
    } else {
        config.buildings.iter().copied().find(eligible)
    }?;
    let cost = market.cost.as_ref()?;
    (frame.view.age != AgeId::Dark && stock.gold >= 550
        || stock.food < plan.age.map_or(300, |a| a.advance_cost.food)
        || stock.wood < 2 * cost.wood)
        .then_some(market)
}

pub(super) fn forming_wave(frame: &TacticalFrame<'_>) -> bool {
    let view = frame.view;
    frame.rules.micro_depth > 0
        && view.age != AgeId::Dark
        && frame.workers.len() >= 10
        && frame
            .own
            .items()
            .iter()
            .filter_map(|e| frame.definition(e))
            .filter(|d| {
                d.production.as_ref().is_some_and(|p| {
                    p.trainable_ids.iter().any(|id| {
                        view.resolved_defs
                            .get(id)
                            .is_some_and(|u| u.combat.is_some() && u.gatherer.is_none())
                    })
                })
            })
            .take(2)
            .count()
            < 2
}

struct Targets {
    food: i32,
    wood: i32,
    stone: i32,
    age_gold: i32,
    age_food: i32,
    wonder_gold: i32,
    imminent: bool,
    funded_age: bool,
    second_line: bool,
    castle_fund: bool,
    operating_food: i32,
}

impl Targets {
    fn new(
        frame: &TacticalFrame<'_>,
        config: &OpeningCatalog<'_>,
        stock: &ResourceBundle,
        age: Option<&AgeDef>,
        ready: bool,
    ) -> Self {
        let view = frame.view;
        let workers = frame.workers.len();
        let has_age_gold = age.is_some_and(|a| stock.gold >= a.advance_cost.gold + 500);
        let funded_age = ready && has_age_gold;
        let imminent = age.is_some_and(|a| stock.food + 400 >= a.advance_cost.food || funded_age);
        let own_defs = || frame.own.items().iter().filter_map(|e| frame.definition(e));
        let second_line = forming_wave(frame) && stock.food >= 150;
        let age_gold = age
            .filter(|_| {
                (view.age == AgeId::Feudal || imminent || has_age_gold)
                    && (!second_line || funded_age)
            })
            .map_or(0, |a| a.advance_cost.gold);
        let age_food = age
            .filter(|_| view.age == AgeId::Feudal || imminent)
            .map_or(0, |a| a.advance_cost.food);
        let surplus = (stock.gold - age_gold).max(0);
        let operating_food = 250 + 5 * workers.min(30) as i32;
        let reserve = if surplus >= 1000 {
            (surplus / 2).min(1800)
        } else {
            0
        };
        let food = operating_food.max(age_food).max(reserve);
        let mut wood = (260 + 4 * workers.min(30) as i32).max(reserve);
        let mut centers =
            own_defs().filter(|d| d.production.as_ref().is_some_and(|p| p.can_advance_age));
        let mut stone = centers
            .next()
            .and_then(|tc| tc.cost.as_ref())
            .filter(|cost| {
                centers.next().is_none()
                    && workers >= 17
                    && stock.food >= operating_food
                    && stock.wood >= cost.wood
            })
            .map_or(0, |cost| cost.stone);
        let mut wonder_gold = 0;
        if reserve > 0 && matches!(view.age, AgeId::Castle | AgeId::Imperial) {
            let castle = config.buildings.iter().find(|d| has_tag(d, "castle"));
            let castle_stone = castle.and_then(|d| d.cost.as_ref()).map_or(0, |c| c.stone);
            if castle.is_some_and(|d| !frame.own.items().iter().any(|e| e.def_id == d.id)) {
                stone = stone.max(castle_stone);
            }
            if view.age == AgeId::Imperial
                && frame.army.len() >= 2 * frame.rules.attack_size as usize
                && !own_defs().any(|d| has_tag(d, "wonder"))
                && let Some(cost) = config
                    .buildings
                    .iter()
                    .find(|d| has_tag(d, "wonder"))
                    .and_then(|d| d.cost.as_ref())
            {
                let completed_castle = frame.own.items().iter().any(|e| {
                    e.is_complete && frame.definition(e).is_some_and(|d| has_tag(d, "castle"))
                });
                let tech_reserve = if !completed_castle {
                    castle_stone
                } else if config.nation.is_some_and(|n| {
                    !n.unique_technologies.is_empty()
                        && n.unique_technologies.is_disjoint(&view.researched_tech_ids)
                }) {
                    400
                } else {
                    0
                };
                stone = stone.max(cost.stone + tech_reserve);
                wood = wood.max(cost.wood);
                wonder_gold = cost.gold;
            }
        }
        let castle_fund = view.age == AgeId::Feudal
            && workers >= 12
            && age.is_some_and(|a| {
                own_defs()
                    .filter(|d| d.age == view.age && d.kind == EntityKind::Building)
                    .count()
                    >= a.required_previous_age_buildings as usize
            });
        Self {
            food,
            wood,
            stone,
            age_gold,
            age_food,
            wonder_gold,
            imminent,
            funded_age,
            second_line,
            castle_fund,
            operating_food,
        }
    }
}

struct Order {
    action: Action,
    resource: ResourceType,
    amount: i32,
    cost: ResourceBundle,
    delay: u32,
}

impl Targets {
    fn order(
        &self,
        stock: &ResourceBundle,
        demand: &ResourceBundle,
        near_cap: bool,
        age_stone: i32,
    ) -> Option<Order> {
        let targets = [self.food, self.wood, self.stone];
        let balance = [stock.food, stock.wood, stock.stone];
        let weights = [demand.food, demand.wood, demand.stone];
        let goods = [ResourceType::Food, ResourceType::Wood, ResourceType::Stone];
        let urgency = [
            if self.funded_age && stock.food < self.age_food {
                7
            } else if stock.food < 100 || self.castle_fund {
                5
            } else if stock.food < self.operating_food {
                3
            } else {
                1
            },
            if stock.wood < 50 && near_cap || self.second_line && stock.wood < 210 {
                6
            } else if stock.wood < 160 {
                4
            } else {
                1
            },
            2,
        ];
        // TS stable sorting keeps food, then wood, then stone on a full tie.
        let buy = (0..3)
            .filter(|&i| targets[i] > balance[i])
            .max_by_key(|&i| {
                (
                    urgency[i],
                    targets[i] - balance[i],
                    weights[i],
                    std::cmp::Reverse(i),
                )
            });
        let surplus = (stock.gold - self.age_gold).max(0);
        let urgent = buy.is_some_and(|i| balance[i] < 100)
            && stock.gold >= 550
            && !self.imminent
            && !self.castle_fund;
        let purse = if urgent && self.wonder_gold == 0 {
            surplus.max(stock.gold.min(300))
        } else {
            (surplus - self.wonder_gold).max(0)
        };
        let mut cost = ResourceBundle {
            food: 0,
            wood: 0,
            gold: 0,
            stone: 0,
        };
        if let Some(i) = buy
            && (purse >= 300
                || purse >= 150 && self.castle_fund && i == 0
                || purse >= 100 && stock.gold >= 550 && balance[i] < 150)
        {
            let lots = ((targets[i] - balance[i] + 99) / 100)
                .min((purse / 300).max(1))
                .min(if surplus >= 1200 { 15 } else { 8 });
            cost.gold = purse.min(300 * lots);
            return Some(Order {
                action: Action::Buy,
                resource: goods[i],
                amount: 100 * lots,
                cost,
                delay: if surplus >= 1200 { 20 } else { 45 },
            });
        }
        let want_gold = 120.max(self.wonder_gold).max(
            self.age_gold
                + if self.castle_fund && stock.food < self.food {
                    200
                } else {
                    0
                },
        );
        if stock.gold >= want_gold && buy.is_none() {
            return None;
        }
        let finish_age =
            self.castle_fund && self.imminent && stock.food < self.age_food && self.stone == 0;
        let keep = [
            self.food,
            self.wood,
            if finish_age {
                age_stone
            } else if self.castle_fund {
                100
            } else {
                180.max(self.stone)
            },
        ];
        let donor = (0..3)
            .filter(|&i| {
                Some(i) != buy && balance[i] >= keep[i] + if self.castle_fund { 100 } else { 200 }
            })
            .max_by_key(|&i| (balance[i] - keep[i], std::cmp::Reverse(i)))?;
        if stock.gold >= want_gold && balance[donor] < 850 {
            return None;
        }
        let amount = 100
            * 6.min((balance[donor] - keep[donor]) / 100)
                .min(2.max((want_gold - stock.gold + 69) / 70));
        match donor {
            0 => cost.food = amount,
            1 => cost.wood = amount,
            _ => cost.stone = amount,
        }
        Some(Order {
            action: Action::Sell,
            resource: goods[donor],
            amount,
            cost,
            delay: 45,
        })
    }
}

impl MarketExchange {
    pub(super) fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        config: &OpeningCatalog<'_>,
        plan: &OpeningPlan<'_>,
        advancing: bool,
    ) {
        let view = frame.view;
        if frame.rules.micro_depth < 1
            || view.tick < self.next
            || !frame
                .own
                .items()
                .iter()
                .any(|e| e.is_complete && frame.definition(e).is_some_and(|d| has_tag(d, "market")))
        {
            return;
        }
        let age = plan.age.filter(|_| !advancing);
        let ready = plan.age_ready && frame.workers.len() >= plan.age_workers;
        if age.is_some_and(|a| {
            budget.can_afford(&a.advance_cost) && (view.age != AgeId::Castle || ready)
        }) {
            return;
        }
        let mut targets = Targets::new(frame, config, budget.funds(), age, ready);
        if let Some(bill) = plan
            .civic
            .filter(|def| has_tag(def, "wonder"))
            .and_then(|def| def.cost.as_ref())
        {
            // The sponsor needs the actual bill, not another castle's stone or an
            // extra emergency food purchase just as the builders become ready.
            if budget.can_afford(bill) {
                return;
            }
            targets.food = bill
                .food
                .max(budget.funds().food.min(targets.operating_food));
            targets.wood = bill.wood;
            targets.stone = bill.stone;
            targets.wonder_gold = bill.gold;
        }
        if let Some(order) = targets.order(
            budget.funds(),
            &plan.demand.weights,
            view.population >= view.population_cap - 2,
            age.map_or(0, |a| a.advance_cost.stone),
        ) && budget.issue(
            SimCommand::MarketTrade {
                player_id: view.player_id,
                queued: None,
                action: order.action,
                resource: order.resource,
                amount: order.amount,
            },
            Some(&order.cost),
        ) {
            self.next = view.tick + order.delay;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // TS open_plains seed 1000, Aegis seat 0, immediately after the first market opens.
    #[test]
    fn castle_fund_trades_stone_for_gold_then_buys_food() {
        let targets = Targets {
            food: 850,
            wood: 308,
            stone: 0,
            age_gold: 400,
            age_food: 850,
            wonder_gold: 0,
            imminent: false,
            funded_age: false,
            second_line: false,
            castle_fund: true,
            operating_food: 310,
        };
        for (stock, demand, action, resource) in [
            (
                [60, 52, 433, 200],
                [166, 61, 3, 2],
                Action::Sell,
                ResourceType::Stone,
            ),
            (
                [20, 62, 571, 100],
                [171, 66, 3, 2],
                Action::Buy,
                ResourceType::Food,
            ),
            (
                [125, 57, 567, 100],
                [166, 61, 3, 2],
                Action::Buy,
                ResourceType::Food,
            ),
        ] {
            let bundle = |[food, wood, gold, stone]: [i32; 4]| ResourceBundle {
                food,
                wood,
                gold,
                stone,
            };
            let order = targets
                .order(&bundle(stock), &bundle(demand), false, 0)
                .expect("TS market order");
            assert_eq!(
                (order.action, order.resource, order.amount, order.delay),
                (action, resource, 100, 45)
            );
        }
    }
}
