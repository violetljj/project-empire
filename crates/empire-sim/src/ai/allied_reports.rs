use super::resource_priorities::resource_parts;
use super::siege_scores::arms_class;
use super::{OrderBudget, TacticalFrame, has_tag};
use crate::engine::{AlliedFlareView, PlayerView};
use empire_contracts::generated::{
    EntityDef, ResourceBundle, ResourceType, SimCommandMapFlareIntent,
};
use std::collections::BTreeMap;

const NAMES: [&str; 4] = ["粮食", "木材", "黄金", "石料"];
const RESOURCES: [ResourceType; 4] = [
    ResourceType::Food,
    ResourceType::Wood,
    ResourceType::Gold,
    ResourceType::Stone,
];

pub struct AlliedReport<'a> {
    pub arms: [i32; 4],
    pub need: Option<ResourceType>,
    pub flare: &'a AlliedFlareView,
}

pub fn requested_resource(note: Option<&str>) -> Option<ResourceType> {
    let name = note?.strip_prefix("请求")?;
    NAMES
        .iter()
        .position(|&label| label == name)
        .map(|i| RESOURCES[i])
}

pub fn allied_reports(view: &PlayerView) -> Vec<AlliedReport<'_>> {
    let mut reports: BTreeMap<_, AlliedReport<'_>> = BTreeMap::new();
    for flare in &view.allied_flares {
        if !view.allied_player_ids.contains(&flare.player_id)
            || flare.intent != SimCommandMapFlareIntent::Ping
            || flare.tick > view.tick
            || view.tick - flare.tick > 900
            || reports
                .get(&flare.player_id)
                .is_some_and(|r| r.flare.tick > flare.tick)
        {
            continue;
        }
        if let Some((arms, need)) = flare.note.as_deref().and_then(parse_report) {
            reports.insert(flare.player_id, AlliedReport { arms, need, flare });
        }
    }
    reports.into_values().collect()
}

pub fn ally_arms(view: &PlayerView) -> Option<[i32; 4]> {
    let mut result = [0; 4];
    for report in allied_reports(view) {
        for (total, amount) in result.iter_mut().zip(report.arms) {
            *total += amount;
        }
    }
    result.iter().any(|&v| v > 0).then_some(result)
}

fn parse_report(note: &str) -> Option<([i32; 4], Option<ResourceType>)> {
    let note = note.strip_prefix("驻地军报：骑")?;
    let (cavalry, rest) = note.split_once(" 射")?;
    let (bows, rest) = rest.split_once(" 步")?;
    let (infantry, rest) = rest.split_once(" 械")?;
    let (siege, needs) = rest.split_once("；短缺：")?;
    let mut arms = [0; 4];
    for (count, value) in arms.iter_mut().zip([cavalry, bows, infantry, siege]) {
        if !(1..=4).contains(&value.len()) || !value.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        *count = value.parse().ok()?;
    }
    let need = if needs == "无" {
        None
    } else {
        Some(RESOURCES[NAMES.iter().position(|&n| n == needs)?])
    };
    Some((arms, need))
}

pub fn field_report(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    buildings: &[&EntityDef],
    project: Option<&ResourceBundle>,
) -> String {
    let mut arms = [0; 4];
    for unit in &frame.army {
        arms[arms_class(frame.definition(unit))] += 1;
    }
    let housing_bill = (frame.view.population >= frame.view.population_cap)
        .then(|| {
            buildings
                .iter()
                .find(|d| has_tag(d, "house"))?
                .cost
                .as_ref()
        })
        .flatten();
    let crew_bill = frame.home.and_then(|home| {
        frame
            .definition(home)?
            .production
            .as_ref()?
            .trainable_ids
            .iter()
            .filter_map(|id| frame.view.resolved_defs.get(id))
            .find(|d| d.gatherer.is_some())?
            .cost
            .as_ref()
    });
    let funds = resource_parts(budget.funds());
    let shortage = [housing_bill, crew_bill, project]
        .into_iter()
        .flatten()
        .find_map(|bill| {
            let parts = resource_parts(bill);
            let mut missing = (0..4).filter(|&i| parts[i] > funds[i]);
            let index = missing.next()?;
            (missing.next().is_none() && parts[index] - funds[index] <= 250).then_some(NAMES[index])
        })
        .unwrap_or("无");
    let [cavalry, bows, infantry, siege] = arms;
    format!("驻地军报：骑{cavalry} 射{bows} 步{infantry} 械{siege}；短缺：{shortage}")
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct OpeningBrief {
    next_poll: u32,
    next_brief: u32,
    next_tribute: u32,
}

impl OpeningBrief {
    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        buildings: &[&EntityDef],
        plan: &super::opening_plan::OpeningPlan<'_>,
        advancing: bool,
    ) {
        use crate::ai::scout_memory::position;
        use empire_contracts::generated::SimCommand;

        let view = frame.view;
        if view.tick < self.next_poll {
            return;
        }
        self.next_poll = view.tick + 30;
        if frame.rules.micro_depth < 2 || view.allied_player_ids.is_empty() {
            return;
        }
        let advance_cost = plan.age.filter(|_| !advancing).map(|a| &a.advance_cost);
        if view.tick >= self.next_tribute
            && plan.threat.is_none()
            && view.victory_countdown.is_none()
        {
            for report in allied_reports(view) {
                let Some(need) = report.need else { continue };
                let index = RESOURCES
                    .iter()
                    .position(|&r| r == need)
                    .expect("known food, wood, gold or stone");
                let reserve = advance_cost.map_or(0, |c| resource_parts(c)[index]);
                let available = resource_parts(budget.funds())[index] - 150.max(reserve);
                let amount = 200.min(available.div_euclid(50) * 50) as i32;
                if amount < 100 {
                    continue;
                }
                let mut cost = ResourceBundle {
                    food: 0,
                    wood: 0,
                    gold: 0,
                    stone: 0,
                };
                *match need {
                    ResourceType::Food => &mut cost.food,
                    ResourceType::Wood => &mut cost.wood,
                    ResourceType::Gold => &mut cost.gold,
                    ResourceType::Stone => &mut cost.stone,
                } = amount;
                if budget.issue(
                    SimCommand::Tribute {
                        player_id: view.player_id,
                        queued: None,
                        target_player_id: report.flare.player_id,
                        resource: need,
                        amount,
                    },
                    Some(&cost),
                ) {
                    self.next_tribute = view.tick + 900;
                    return;
                }
            }
        }
        if view.tick >= self.next_brief
            && plan.threat.is_none()
            && view.victory_countdown.is_none()
            && !super::treaty_active(view)
            && let Some(home) = frame.home
        {
            let project = plan.yard.and_then(|d| d.cost.as_ref()).or(advance_cost);
            let note = field_report(frame, budget, buildings, project);
            if budget.issue(
                SimCommand::MapFlare {
                    player_id: view.player_id,
                    queued: None,
                    target: position(home),
                    intent: Some(SimCommandMapFlareIntent::Ping),
                    note: Some(note),
                },
                None,
            ) {
                self.next_brief = view.tick + 540;
            }
        }
    }
}
