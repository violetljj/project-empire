use std::collections::BTreeMap;

use empire_contracts::generated::{
    EntityActionState, EntityDef, MarketPrices, ProductionQueueItemView,
    ProductionQueueItemViewKind, ResourceBundle, ResourceType, SeasonId,
    SimCommandMarketTradeAction, Vec2i,
};
use serde::de::DeserializeOwned;
use serde_json::Value;

use crate::math::StateHasher;

use super::gathering::{GatherModifiers, gather_work, repair_work};
use super::resources::{credit, spend};
use super::walls::{can_replace_building, orientation, refund_wall};
use super::{
    Battlement, BattlementUnit, BuildingTiles, EntityAreaIndex, GatherAssignments, MarketFee,
    SeasonClock, TileRect, advance_production, assign_battlements, can_deliver_resource,
    can_gather_resource, compute_interact_reach, effective_market_prices, exchange_market,
    hash_production_payment, is_within_interact_reach,
};

fn fixture() -> Value {
    serde_json::from_str(include_str!("fixtures/functions.json"))
        .expect("valid TS function fixture")
}

fn decode<T: DeserializeOwned>(value: &Value) -> T {
    serde_json::from_value(value.clone()).expect("fixture follows the generated contract")
}

fn number(value: &Value) -> i32 {
    value.as_i64().expect("integer fixture field") as i32
}

fn def(fixture: &Value, alias: &str) -> EntityDef {
    if alias == "circle" {
        decode(&fixture["circle"])
    } else {
        decode(&fixture["defs"][fixture["defAliases"][alias].as_str().unwrap_or(alias)])
    }
}

#[test]
fn function_parity_gather_reach_and_rates() {
    let input = fixture();
    let worker = def(&input, "worker");
    assert_eq!(
        compute_interact_reach(&def(&input, "tree"), 320),
        number(&input["centerReach"])
    );
    for case in input["reachCases"].as_array().expect("reach list") {
        let target = def(&input, case["def"].as_str().expect("definition alias"));
        let pos = Vec2i {
            x: number(&case["x"]),
            y: number(&case["y"]),
        };
        let size = (
            case["width"].as_i64().map(|x| x as i32),
            case["height"].as_i64().map(|x| x as i32),
        );
        assert_eq!(
            is_within_interact_reach(
                &pos,
                decode::<EntityActionState>(&case["action"]),
                &worker,
                &Vec2i { x: 0, y: 0 },
                &target,
                size
            ),
            case["inReach"].as_bool().expect("reach output"),
            "{case}"
        );
    }
    for case in input["validJobs"].as_array().expect("job list") {
        let actor = def(&input, case["actor"].as_str().expect("actor alias"));
        let target = def(&input, case["target"].as_str().expect("target alias"));
        assert_eq!(
            can_gather_resource(&actor, &target),
            case["gather"].as_bool().expect("gather output")
        );
        assert_eq!(
            can_deliver_resource(&actor, &target, decode::<ResourceType>(&case["resource"])),
            case["deliver"].as_bool().expect("deliver output"),
        );
    }
    for case in input["gatherRates"].as_array().expect("gather rate list") {
        let target = def(&input, case["defId"].as_str().expect("resource definition"));
        let modifier = number(&case["modifier"]);
        let modifiers = GatherModifiers {
            edict_pct: 0,
            farm_pct: modifier,
            mining_pct: modifier,
            weary: case["weary"].as_bool().expect("weariness flag"),
            estate_bonus_bps: 0,
        };
        assert_eq!(
            gather_work(
                number(&case["base"]),
                &target,
                decode(&case["resource"]),
                modifiers,
                number(&case["tick"]) as u32
            ),
            number(&case["work"]),
            "{case}",
        );
    }
}

#[test]
fn function_parity_spatial_and_gather_indexes() {
    let input = fixture();
    let mut area = EntityAreaIndex::default();
    area.sync([(9, -1, 10), (4, 20, 20), (2, 8100, 8000)]);
    assert_eq!(
        area.around(0, 20, 100),
        decode::<Vec<u32>>(&input["area"]["areaFirst"])
    );
    area.sync([(4, 20, 20)]);
    area.append(7, -3, 3);
    assert_eq!(
        area.around(0, 20, 100),
        decode::<Vec<u32>>(&input["area"]["areaSecond"])
    );

    let mut tiles = BuildingTiles::default();
    let house = TileRect {
        x: -1,
        y: 2,
        width: 2,
        height: 1,
    };
    tiles.track(9, house);
    tiles.track(
        2,
        TileRect {
            x: 0,
            y: 2,
            width: 1,
            height: 2,
        },
    );
    assert_eq!(
        tiles.at(0, 2),
        decode::<Vec<u32>>(&input["tiles"]["tileOverlap"])
    );
    assert_eq!(
        tiles.within(TileRect {
            x: -1,
            y: 1,
            width: 3,
            height: 3
        }),
        decode::<Vec<u32>>(&input["tiles"]["tileWithin"])
    );
    tiles.track(9, TileRect { y: 3, ..house });
    assert_eq!(
        tiles.at(0, 3),
        decode::<Vec<u32>>(&input["tiles"]["tileRelocated"])
    );
    tiles.untrack(2);
    assert_eq!(
        tiles.at(0, 3),
        decode::<Vec<u32>>(&input["tiles"]["tileRemoved"])
    );

    let mut assignments = GatherAssignments::default();
    assignments.track(12, Some(9));
    assignments.track(3, Some(9));
    assignments.track(5, Some(9));
    assert_eq!(
        assignments.workers_at(9).collect::<Vec<_>>(),
        decode::<Vec<u32>>(&input["assignments"]["ordered"])
    );
    assert_eq!(
        assignments.count_at(9, Some(12), |id| id != 3),
        number(&input["assignments"]["selected"]) as usize
    );
    assignments.track(3, Some(8));
    assignments.track(12, None);
    assert_eq!(
        assignments.workers_at(9).collect::<Vec<_>>(),
        decode::<Vec<u32>>(&input["assignments"]["released"])
    );
}

#[test]
fn function_parity_repair_fraction_and_materials() {
    let input = fixture();
    for case in input["repairs"].as_array().expect("repair work cases") {
        let result = repair_work(
            number(&case["damage"]),
            number(&case["powerMilli"]),
            decode(&case["woodLimit"]),
            decode(&case["stoneLimit"]),
        );
        assert_eq!(result, decode::<(i32, i32, i32)>(&case["result"]), "{case}");
    }
}

#[test]
fn function_parity_production_payment_and_queue() {
    let input = fixture();
    let expected = &input["production"];
    let cost = def(&input, "worker").cost.expect("villager cost");
    let mut stock = ResourceBundle {
        food: 100,
        wood: 100,
        gold: 100,
        stone: 100,
    };
    spend(&mut stock, &cost);
    assert_eq!(stock, decode(&expected["afterPayment"]));
    let payment = (1, cost.clone());
    let mut hash = StateHasher::default();
    hash_production_payment(Some(&payment), 1, Some(&cost), &mut hash);
    assert_eq!(hash.digest(), decode::<u32>(&expected["sameOwnerHash"]));
    let mut hash = StateHasher::default();
    hash_production_payment(Some(&payment), 2, None, &mut hash);
    assert_eq!(hash.digest(), decode::<u32>(&expected["changedOwnerHash"]));
    credit(&mut stock, &payment.1);
    assert_eq!(stock, decode(&expected["afterRefund"]));
    let mut item = ProductionQueueItemView {
        kind: ProductionQueueItemViewKind::Unit,
        id: "villager".into(),
        branch_id: None,
        progress_ticks: 0,
        total_ticks: 2,
    };
    assert!(!advance_production(&mut item, 15, 15, 1));
    assert!(!advance_production(&mut item, 15, 15, 1));
    assert_eq!(item.progress_ticks, number(&expected["atCap"]));
    assert!(advance_production(&mut item, 15, 16, 1));
    assert_eq!(
        [item.id],
        decode::<Vec<String>>(&expected["spawned"]).as_slice()
    );
}

#[test]
fn function_parity_market_lots_and_seasons() {
    let input = fixture();
    let mut stock = ResourceBundle {
        food: 450,
        wood: 450,
        gold: 450,
        stone: 450,
    };
    let mut prices = MarketPrices {
        food: 60,
        wood: 148,
        stone: 130,
    };
    for case in input["marketSteps"].as_array().expect("market orders") {
        let guild = case["guild"].as_bool().expect("guild flag");
        exchange_market(
            &mut stock,
            &mut prices,
            decode::<ResourceType>(&case["resource"]),
            decode::<SimCommandMarketTradeAction>(&case["action"]),
            number(&case["amount"]),
            MarketFee {
                basis_points: 2000,
                guild,
                guild_buyback: true,
            },
        );
        assert_eq!(stock, decode(&case["stock"]), "{case}");
        assert_eq!(prices, decode(&case["prices"]), "{case}");
        assert_eq!(
            effective_market_prices(&prices, guild),
            decode(&case["quote"]),
            "{case}"
        );
    }

    let mut clock = SeasonClock::default();
    for case in input["seasonSteps"].as_array().expect("season clock") {
        let advance = clock.advance(decode(&case["tick"]));
        assert_eq!(clock.season(), decode::<SeasonId>(&case["season"]));
        assert_eq!(
            clock.frozen(),
            case["frozen"].as_bool().expect("freeze state")
        );
        assert_eq!(
            advance.season_changed,
            case["changed"].as_bool().expect("season change")
        );
        assert_eq!(clock.farm_bonus_pct(), number(&case["bonus"]));
        let mut hasher = StateHasher::default();
        clock.write_hash(&mut hasher);
        assert_eq!(hasher.digest(), decode::<u32>(&case["hash"]));
    }
}

#[test]
fn function_parity_wall_salvage_and_battlements() {
    let input = fixture();
    let allowed = input["replacement"].as_array().expect("replacement cases");
    for case in allowed {
        let incoming = def(&input, case["incoming"].as_str().expect("incoming wall ID"));
        let existing = def(&input, case["existing"].as_str().expect("existing wall ID"));
        assert_eq!(
            can_replace_building(&incoming, &existing),
            case["allowed"].as_bool().expect("replacement result")
        );
    }
    let mut price = ResourceBundle {
        food: 50,
        wood: 50,
        gold: 50,
        stone: 50,
    };
    let stone = def(&input, "stone_wall");
    let paid = stone.cost.as_ref().expect("stone wall cost");
    refund_wall(&mut price, paid, 75, 100);
    refund_wall(&mut price, paid, 30, 40);
    assert_eq!(price, decode(&input["wallPayment"]));

    let network = &input["wallNetwork"];
    let attributes = stone.garrison.as_ref().expect("stone wall garrison");
    let origin = decode::<u32>(&network["originId"]);
    let mut tiles = BuildingTiles::default();
    let walls: BTreeMap<_, _> = network["walls"]
        .as_array()
        .expect("network walls")
        .iter()
        .filter(|wall| number(&wall["ownerId"]) == 0)
        .map(|wall| {
            let id = decode(&wall["id"]);
            let rect = TileRect {
                x: number(&wall["x"]),
                y: number(&wall["y"]),
                width: 1,
                height: 1,
            };
            tiles.track(id, rect);
            (
                id,
                Battlement {
                    id,
                    rect,
                    occupied: 0,
                    capacity: attributes.capacity,
                    allowed_tags: &attributes.allowed_tags,
                },
            )
        })
        .collect();
    assert_eq!(
        orientation(walls[&origin].rect, false, 0, |x, y| !tiles
            .at(x, y)
            .is_empty()),
        number(&network["facing"])
    );
    let archer = def(&input, "archer");
    let units: Vec<_> = decode::<Vec<u32>>(&network["unitIds"])
        .into_iter()
        .map(|id| BattlementUnit {
            id,
            tags: &archer.tags,
            carries_passengers: false,
        })
        .collect();
    let orders = decode::<Vec<(u32, u32)>>(&network["approaching"])
        .into_iter()
        .collect();
    assert_eq!(
        assign_battlements(origin, &walls, &tiles, &units, &orders),
        decode::<Vec<(u32, u32)>>(&network["expected"])
    );
}
