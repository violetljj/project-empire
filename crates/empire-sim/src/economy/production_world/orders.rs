use crate::economy::{
    TileRect,
    city::{assign_builders, builders, reject, reject_treaty},
    gathering::has_tag,
    resources::{contains, credit, spend},
    world_helpers::{AGE_NAMES, age_id, age_rank, civ, index_buildings, placement, row_contains},
};
use crate::{
    engine::{Entity, Player, World},
    mechanics::{self, herd, plunder},
    rules::research_cost,
};
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, EntityKind, ProductionQueueItemView,
    ProductionQueueItemViewKind as Kind, ResourceBundle, SimCommand,
};

fn own_building(world: &World, owner: i32, id: u32) -> Option<&Entity> {
    world.entities.get(id).filter(|entity| {
        entity.owner_id == owner
            && entity.is_complete
            && entity.action != Action::Dead
            && !mechanics::packable::packing(world, id)
            && !mechanics::temple::busy(world, id)
    })
}

fn unique_unit(civilization: &serde_json::Value, id: &str) -> bool {
    civilization["uniqueUnitId"].as_str() == Some(id)
        || row_contains(civilization, "extraUniqueUnitIds", id)
}

pub(crate) fn unit_available(world: &World, owner: &Player, id: &str) -> bool {
    let own = civ(world, owner);
    !row_contains(own, "disabledEntityIds", id)
        && mechanics::influence::available(world, owner.player_id, id)
        && (unique_unit(own, id)
            || !world
                .registry
                .table("civilizations")
                .into_iter()
                .flatten()
                .any(|other| unique_unit(other, id)))
}

fn enqueue(
    world: &mut World,
    building: u32,
    payer: i32,
    item: ProductionQueueItemView,
    cost: ResourceBundle,
) {
    spend(
        &mut world
            .players
            .get_mut(&payer)
            .expect("payer exists")
            .resources,
        &cost,
    );
    let entity = world.entities.get_mut(building).expect("producer exists");
    entity
        .production_payments
        .resize(entity.production_queue.len(), None);
    entity.production_payments.push(Some((payer, cost)));
    entity.production_queue.push(item);
}

pub(in crate::economy) fn train(
    world: &mut World,
    owner: i32,
    building_id: u32,
    unit_id: &str,
    count: i32,
) {
    let Some(building) = own_building(world, owner, building_id) else {
        return;
    };
    let player = &world.players[&owner];
    let Some(def) = player
        .resolved_defs
        .get(unit_id)
        .filter(|def| def.kind == EntityKind::Unit)
        .cloned()
    else {
        return;
    };
    let Some(cost) = crate::regiments::training_cost(world, &def).or_else(|| def.cost.clone())
    else {
        return;
    };
    if !unit_available(world, player, unit_id) {
        return;
    }
    let host = world.get_def_for_entity(building);
    let civ = civ(world, player);
    let listed = host
        .production
        .as_ref()
        .is_some_and(|p| p.trainable_ids.iter().any(|id| id == unit_id));
    if !listed && (civ["uniqueUnitId"].as_str() != Some(unit_id) || !has_tag(host, "castle")) {
        return;
    }
    let early = listed
        && has_tag(host, "unique_building")
        && age_rank(player.age) >= age_rank(AgeId::Castle);
    if !early && age_rank(player.age) < age_rank(def.age) {
        return;
    }
    let total_ticks = def.train_ticks.max(1);
    let previous_len = building.production_queue.len();
    let count = count.min((15usize.saturating_sub(previous_len)) as i32);
    let fame_cost = mechanics::fame::hero_cost(world, owner, unit_id);
    let arms = mechanics::chain::cost(world, owner, unit_id, false);
    let mut missing_arms = false;
    let mut missing_fame = false;
    let mut queued = 0;
    let mut missing_livestock = false;
    for _ in 0..count {
        if !contains(&world.players[&owner].resources, &cost) {
            break;
        }
        if fame_cost > 0 && mechanics::fame::balance(world, owner) < fame_cost {
            missing_fame = true;
            break;
        }
        if arms > 0 && mechanics::chain::balance(world, owner) < arms {
            missing_arms = true;
            break;
        }
        if !herd::reserve(world, owner, building_id, previous_len + queued, &def) {
            missing_livestock = true;
            break;
        }
        mechanics::fame::pay(world, owner, fame_cost);
        mechanics::chain::pay(world, owner, arms);
        enqueue(
            world,
            building_id,
            owner,
            ProductionQueueItemView {
                kind: Kind::Unit,
                id: unit_id.to_owned(),
                branch_id: None,
                progress_ticks: 0,
                total_ticks,
            },
            cost.clone(),
        );
        queued += 1;
    }
    if queued == 0 {
        let reason = if previous_len >= 15 {
            "queue_full"
        } else if missing_fame {
            "insufficient_fame"
        } else if missing_livestock {
            "insufficient_livestock"
        } else if missing_arms {
            "insufficient_armaments"
        } else {
            "insufficient_resources"
        };
        reject(world, owner, reason);
    }
}

pub(in crate::economy) fn cancel(world: &mut World, owner: i32, id: u32, index: i32) {
    let Some(building) = own_building(world, owner, id) else {
        return;
    };
    let Ok(index) = usize::try_from(index) else {
        return;
    };
    let Some(Some((payer, price))) = building.production_payments.get(index).cloned() else {
        return;
    };
    if index >= building.production_queue.len() {
        return;
    }
    if let Some(player) = world.players.get_mut(&payer) {
        credit(&mut player.resources, &price);
    }
    let building = world.entities.get_mut(id).expect("producer exists");
    building.production_payments.remove(index);
    let item = building.production_queue.remove(index);
    herd::remove_order(world, id, index, false);
    if item.kind == Kind::Unit {
        mechanics::fame::refund_hero(world, payer, &item.id);
    }
    mechanics::chain::refund(world, payer, &item);
    mechanics::patent::refund_age(world, payer, &item);
    mechanics::refund_age(world, owner, &item);
}

fn tech_conflict(world: &World, owner: &Player, tech: &serde_json::Value) -> bool {
    let id = tech["id"].as_str().expect("tech has id");
    let group = tech["exclusiveGroup"].as_str();
    let conflicts = |other: &str| {
        other != id
            && group.is_some()
            && world
                .table_row("techs", other)
                .and_then(|row| row["exclusiveGroup"].as_str())
                == group
    };
    owner.researched_tech_ids.iter().any(|id| conflicts(id))
        || world
            .entities
            .iter()
            .filter(|entity| entity.owner_id == owner.player_id && entity.action != Action::Dead)
            .any(|entity| {
                entity
                    .production_queue
                    .iter()
                    .any(|item| item.kind == Kind::Tech && (item.id == id || conflicts(&item.id)))
            })
}

pub(in crate::economy) fn research(world: &mut World, owner: i32, building_id: u32, tech_id: &str) {
    let Some(building) = own_building(world, owner, building_id) else {
        return;
    };
    let Some(tech) = world.table_row("techs", tech_id) else {
        return;
    };
    let player = &world.players[&owner];
    let own = civ(world, player);
    if row_contains(own, "disabledTechIds", tech_id)
        || !mechanics::unlocked(world, owner, tech_id, true)
        || player.researched_tech_ids.contains(tech_id)
        || tech["requiresTechIds"]
            .as_array()
            .into_iter()
            .flatten()
            .any(|id| {
                id.as_str()
                    .is_none_or(|id| !player.researched_tech_ids.contains(id))
            })
        || tech_conflict(world, player, tech)
    {
        return;
    }
    let is_own_unique = row_contains(own, "uniqueTechIds", tech_id);
    if !is_own_unique
        && world
            .registry
            .table("civilizations")
            .into_iter()
            .flatten()
            .any(|civ| row_contains(civ, "uniqueTechIds", tech_id))
    {
        return;
    }
    let host = world.get_def_for_entity(building);
    let listed = row_contains(tech, "researchedAtIds", &building.def_id)
        || host
            .production
            .as_ref()
            .is_some_and(|p| p.researchable_ids.iter().any(|id| id == tech_id));
    if !listed && !(is_own_unique && has_tag(host, "castle")) {
        return;
    }
    if age_rank(player.age) < tech["age"].as_str().and_then(age_id).map_or(0, age_rank) {
        return;
    }
    let Ok(cost) = serde_json::from_value::<ResourceBundle>(tech["cost"].clone()) else {
        return;
    };
    let cost = research_cost(world, owner, &cost);
    if !contains(&player.resources, &cost) {
        return;
    }
    let total_ticks = tech["researchTicks"].as_i64().unwrap_or(1).max(1) as i32;
    let arms = mechanics::chain::cost(world, owner, tech_id, true);
    if arms > mechanics::chain::balance(world, owner) {
        reject(world, owner, "insufficient_armaments");
        return;
    }
    mechanics::chain::pay(world, owner, arms);
    enqueue(
        world,
        building_id,
        owner,
        ProductionQueueItemView {
            kind: Kind::Tech,
            id: tech_id.to_owned(),
            branch_id: None,
            progress_ticks: 0,
            total_ticks,
        },
        cost,
    );
}

fn has_pending_age(world: &World, owner: i32) -> bool {
    world.entities.iter().any(|entity| {
        entity.owner_id == owner
            && entity.action != Action::Dead
            && entity.hp > 0
            && ((!entity.is_complete && entity.landmark_age_target.is_some())
                || entity
                    .production_queue
                    .iter()
                    .any(|item| item.kind == Kind::Age))
    })
}

pub(in crate::economy) fn queue_age(world: &mut World, order: &SimCommand) {
    if mechanics::temple::order(world, order) {
        return;
    }
    let SimCommand::AdvanceAge {
        player_id,
        building_id,
        target_age,
        branch_id,
        landmark_tile,
        builder_ids,
        ..
    } = order
    else {
        return;
    };
    let owner = *player_id;
    let Some(building) = own_building(world, owner, *building_id) else {
        return;
    };
    let player = &world.players[&owner];
    if !world
        .get_def_for_entity(building)
        .production
        .as_ref()
        .is_some_and(|p| p.can_advance_age)
        || age_rank(*target_age) != age_rank(player.age) + 1
        || has_pending_age(world, owner)
    {
        return;
    }
    let age = AGE_NAMES[age_rank(*target_age)];
    let Some(age_def) = world.table_row("ages", age) else {
        return;
    };
    if let Some(quote) = mechanics::advancement(world, owner, *target_age, branch_id.as_deref()) {
        let quote = match quote {
            Ok(quote) => quote,
            Err(reason) => {
                reject(world, owner, reason);
                return;
            }
        };
        if !contains(&player.resources, &quote.resources)
            || plunder::balance(world, owner) < quote.plunder
        {
            reject(world, owner, "insufficient_resources");
            return;
        }
        if landmark_tile.is_some() {
            reject(world, owner, "age_requires_confirmation");
            return;
        }
        let total_ticks = age_def["advanceTicks"].as_i64().unwrap_or(1).max(1) as i32;
        if !mechanics::patent::pay_age(world, owner, *target_age) {
            reject(world, owner, "insufficient_patents");
            return;
        }
        if quote.purchase {
            spend(
                &mut world
                    .players
                    .get_mut(&owner)
                    .expect("purchasing seat")
                    .resources,
                &quote.resources,
            );
            mechanics::complete_age(world, owner, *target_age, branch_id.as_deref());
            return;
        }
        plunder::spend(world, owner, quote.plunder);
        enqueue(
            world,
            *building_id,
            owner,
            ProductionQueueItemView {
                kind: Kind::Age,
                id: age.into(),
                branch_id: branch_id.clone(),
                progress_ticks: 0,
                total_ticks,
            },
            quote.resources,
        );
        return;
    }
    let Ok(cost) = serde_json::from_value::<ResourceBundle>(age_def["advanceCost"].clone()) else {
        return;
    };
    if !contains(&player.resources, &cost) {
        return;
    }
    if let Some(tile) = landmark_tile {
        let Some(branch) = branch_id.as_deref().and_then(|id| {
            age_def["branches"]
                .as_array()
                .into_iter()
                .flatten()
                .find(|branch| branch["id"].as_str() == Some(id))
        }) else {
            return;
        };
        let Some(def) = branch["landmarkBuildingId"]
            .as_str()
            .and_then(|id| player.resolved_defs.get(id))
            .filter(|def| {
                def.kind == EntityKind::Building
                    && !row_contains(civ(world, player), "disabledEntityIds", &def.id)
            })
            .cloned()
        else {
            return;
        };
        let width = def.footprint.tiles_x.unwrap_or(1);
        let height = def.footprint.tiles_y.unwrap_or(1);
        let rect = TileRect {
            x: tile.x,
            y: tile.y,
            width,
            height,
        };
        if !world
            .nav
            .can_place_building(tile.x, tile.y, width, height, None)
        {
            return;
        }
        let required = age_def["requiredPreviousAgeBuildings"]
            .as_i64()
            .unwrap_or_default()
            .max(0) as usize;
        let previous = world
            .entities
            .iter()
            .filter(|entity| {
                let def = world.get_def_for_entity(entity);
                entity.owner_id == owner
                    && entity.is_complete
                    && entity.action != Action::Dead
                    && def.kind == EntityKind::Building
                    && def.age == player.age
            })
            .take(required)
            .count();
        if previous < required || reject_treaty(world, owner, rect, &def) {
            return;
        }
        if !index_buildings(world).within(rect).is_empty() {
            reject(world, owner, "invalid_placement");
            return;
        }
        let Ok(site_id) =
            world.spawn_entity_at_tile(&placement(def.id.clone(), owner, tile.x, tile.y), false)
        else {
            return;
        };
        spend(
            &mut world
                .players
                .get_mut(&owner)
                .expect("owner exists")
                .resources,
            &cost,
        );
        let site = world.entities.get_mut(site_id).expect("landmark exists");
        site.paid_build_cost = Some(cost);
        site.landmark_age_target = Some(*target_age);
        site.landmark_branch_id = branch_id.clone();
        let builders: Vec<_> = builders(world, owner, builder_ids.as_deref().unwrap_or(&[]), &def)
            .into_iter()
            .filter(|&id| {
                has_tag(
                    world.get_def_for_entity(world.entities.get(id).expect("builder exists")),
                    "villager",
                )
            })
            .collect();
        assign_builders(world, &builders, site_id);
        return;
    }
    let total_ticks = age_def["advanceTicks"].as_i64().unwrap_or(1).max(1) as i32;
    enqueue(
        world,
        *building_id,
        owner,
        ProductionQueueItemView {
            kind: Kind::Age,
            id: age.to_owned(),
            branch_id: branch_id.clone(),
            progress_ticks: 0,
            total_ticks,
        },
        cost,
    );
}
