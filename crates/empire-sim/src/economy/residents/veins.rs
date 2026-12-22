//! A working mine bordering a rich deposit extracts more per load. This
//! does not teleport the cargo: a carrier still has to reach a real depot.
use empire_contracts::generated::{EntityActionState, EntityDef, EntityKind, ResourceType};

use super::{config::WorkplaceRule, logistics::neighboring};
use crate::{
    economy::{TileRect, world_helpers::building_rect},
    engine::{PlayerView, Roster, World},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Extraction {
    pub resource: ResourceType,
    pub base: i32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Deposit {
    pub id: u32,
    pub rate_pct: i32,
    pub remaining: i32,
}

impl Extraction {
    pub(super) fn new(site: &EntityDef, recipe: &WorkplaceRule) -> Option<Self> {
        (matches!(recipe.resource, ResourceType::Gold | ResourceType::Stone)
            && site
                .drop_off_resources
                .as_deref()?
                .contains(&recipe.resource))
        .then_some(Self {
            resource: recipe.resource,
            base: recipe.batch_amount,
        })
    }

    fn choose<'a>(
        self,
        site: TileRect,
        deposits: impl Iterator<Item = (u32, TileRect, i32, &'a EntityDef)>,
    ) -> Option<Deposit> {
        deposits
            .filter_map(|(id, rect, remaining, def)| {
                if remaining <= 0
                    || !neighboring(site, rect)
                    || def.kind != EntityKind::Resource
                    || def.resource_node.as_ref()?.resource_type != self.resource
                {
                    return None;
                }
                let rate_pct = def.gather_rate_multiplier_pct.filter(|&n| n > 100)?;
                Some(Deposit {
                    id,
                    rate_pct,
                    remaining,
                })
            })
            .min_by_key(|node| (-node.rate_pct, node.id))
    }

    /// Only current observations can confirm a bonus. A previously surveyed
    /// deposit could have been exhausted while its mine was in the fog.
    pub fn visible(self, seat: &PlayerView, site: TileRect) -> Option<Deposit> {
        self.choose(
            site,
            seat.discovered_resources.iter().filter_map(|node| {
                if node.owner_id != -1
                    || node.action == EntityActionState::Dead
                    || !seat.is_visible(node.x.div_euclid(1000), node.y.div_euclid(1000))
                {
                    return None;
                }
                let def = seat.resolved_defs.get(&node.def_id)?;
                let width = node.footprint_tiles_x.or(def.footprint.tiles_x)?;
                let height = node.footprint_tiles_y.or(def.footprint.tiles_y)?;
                let rect = TileRect {
                    x: (node.x - width * 500).div_euclid(1000),
                    y: (node.y - height * 500).div_euclid(1000),
                    width,
                    height,
                };
                Some((node.id, rect, node.resource_remaining?, def))
            }),
        )
    }

    /// Over five 8-unit batches, 180% gives 14, 14, 15, 14, 15 (72),
    /// not 70 from rounding each load down. A last partial load uses only
    /// the remaining stock, and a depleted deposit grants no more bonus.
    pub fn batch(self, deposit: Deposit, fraction: u8) -> (i32, u8) {
        let scaled = i64::from(self.base) * i64::from(deposit.rate_pct) + i64::from(fraction);
        let amount = (scaled / 100).min(i64::from(deposit.remaining)) as i32;
        let next = if amount == deposit.remaining {
            0
        } else {
            (scaled % 100) as u8
        };
        (amount, next)
    }
}

pub(super) fn load(
    world: &mut World,
    workplace: u32,
    recipe: &WorkplaceRule,
    fraction: &mut u8,
) -> i32 {
    let site = world.entities.get(workplace).expect("assigned workplace");
    let def = world.get_def_for_entity(site);
    let link = Extraction::new(def, recipe)
        .zip(building_rect(site, def))
        .and_then(|(plan, rect)| {
            // Inspect the sparse set only when a batch actually finishes.
            // Each worker debits before the next one inspects the stock.
            let deposit = plan.choose(
                rect,
                world
                    .entities
                    .roster(Roster::OreDeposits)
                    .filter_map(|node| {
                        let remaining = node.resource_remaining?;
                        let def = world.get_def_for_entity(node);
                        Some((node.id, building_rect(node, def)?, remaining, def))
                    }),
            )?;
            Some((plan, deposit))
        });
    let Some((plan, deposit)) = link else {
        *fraction = 0;
        return crate::mechanics::terrace::yield_on(
            world,
            site.owner_id,
            site,
            recipe.resource,
            recipe.batch_amount,
        );
    };
    let (amount, rest) = plan.batch(deposit, *fraction);
    *fraction = rest;
    let node = world
        .entities
        .get_mut(deposit.id)
        .expect("deposit selected this turn");
    node.resource_remaining = Some(deposit.remaining - amount);
    if amount == deposit.remaining {
        world.deplete_resource(deposit.id);
    }
    amount
}
