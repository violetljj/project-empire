use super::*;
use crate::ai::tests::ts_fixture_rules;
use empire_contracts::generated::AIDifficulty;
use serde::Deserialize;

#[derive(Deserialize)]
struct Fixture {
    budgets: Vec<Case>,
}

#[derive(Deserialize)]
struct Case {
    input: Observations,
    expected: Expected,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Observations {
    tick: i32,
    funds: ResourceBundle,
    difficulty: AIDifficulty,
    history: VecDeque<i32>,
    tactical_history: VecDeque<i32>,
    countdown: bool,
    contact: bool,
    operations: Vec<Operation>,
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
enum Operation {
    Issue {
        command: SimCommand,
        cost: Option<ResourceBundle>,
    },
    Hold {
        ids: Vec<u32>,
    },
    Tactical {
        reserve: usize,
    },
    Economic,
    Emergency {
        active: bool,
    },
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Expected {
    accepted: Vec<bool>,
    funds: ResourceBundle,
    commands: Vec<SimCommand>,
    history: VecDeque<i32>,
    tactical_history: VecDeque<i32>,
}

#[test]
fn ts_command_budget_and_coalescing_with_tactical_history() {
    let fixture: Fixture = serde_json::from_str(include_str!("../fixtures/pure.json"))
        .expect("TS AI budget reference");
    for (index, case) in fixture.budgets.into_iter().enumerate() {
        let input = case.input;
        let mut history = OrderHistory {
            minute: input.history,
            tactical: input.tactical_history,
        };
        let mut budget = OrderBudget::new(
            BudgetObservation {
                tick: input.tick,
                resources: &input.funds,
                victory_countdown: input.countdown,
                enemy_contact: input.contact,
            },
            ts_fixture_rules(input.difficulty),
            &mut history,
        );
        let mut accepted = Vec::new();
        for op in input.operations {
            match op {
                Operation::Issue { command, cost } => {
                    accepted.push(budget.issue(command, cost.as_ref()))
                }
                Operation::Hold { ids } => budget.hold(&ids),
                Operation::Tactical { reserve } => budget.use_tactical_lane(reserve),
                Operation::Economic => budget.use_economic_lane(),
                Operation::Emergency { active } => budget.spend_emergency_reserve(active),
            }
        }
        assert_eq!(accepted, case.expected.accepted, "budget case {index}");
        assert_eq!(budget.funds(), &case.expected.funds, "budget case {index}");
        assert_eq!(
            budget.into_commands(),
            case.expected.commands,
            "budget case {index}"
        );
        assert_eq!(history.minute, case.expected.history, "budget case {index}");
        assert_eq!(
            history.tactical, case.expected.tactical_history,
            "budget case {index}"
        );
    }
}
