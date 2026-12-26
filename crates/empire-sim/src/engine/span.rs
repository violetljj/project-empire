use super::{Entity, World};
use empire_contracts::generated::EntityDef;
use std::collections::BTreeMap;

pub(super) type SpanDefs = BTreeMap<u32, BTreeMap<(i32, i32), u32>>;

impl World {
    pub(super) fn register_span(&mut self, e: &mut Entity, size: (i32, i32), def: EntityDef) {
        let base = e.base_definition_index;
        let sizes = self
            .span_defs
            .entry(e.owner_id)
            .or_default()
            .entry(base)
            .or_default();
        if let Some(&index) = sizes.get(&size) {
            self.indexed_definitions.replace(index as usize, def);
            e.definition_index = index;
            return;
        }
        let index = self.indexed_definitions.len() as u32;
        self.indexed_definitions.push(def);
        sizes.insert(size, index);
        e.definition_index = index;
        // A transfer may have left an existing entity on the base slot until
        // this span was built for its new owner.
        for existing in self.entities.iter_mut().filter(|other| {
            other.owner_id == e.owner_id
                && other.base_definition_index == base
                && other.footprint_tiles_x.zip(other.footprint_tiles_y) == Some(size)
        }) {
            existing.definition_index = index;
        }
    }
}
pub(super) fn variant(base: &EntityDef, x: i32, y: i32) -> Option<EntityDef> {
    if base.footprint.quarter_turn == Some(true) || base.footprint.arcade_width.is_some() {
        if base.footprint.tiles_x.zip(base.footprint.tiles_y) == Some((x, y))
            || !super::plots::accepts(&base.footprint, x, y)
        {
            return None;
        }
        let mut d = base.clone();
        d.footprint.tiles_x = Some(x);
        d.footprint.tiles_y = Some(y);
        return Some(d);
    }
    let rule = base.footprint.variable_span.as_ref()?;
    if (x, y)
        == (
            base.footprint.tiles_x.unwrap_or(1),
            base.footprint.tiles_y.unwrap_or(1),
        )
    {
        return None;
    }
    let extra = x.max(y) - 1;
    let mut d = base.clone();
    d.footprint.tiles_x = Some(x);
    d.footprint.tiles_y = Some(y);
    d.build_ticks += extra * rule.extra_tile_build_ticks;
    if let Some(h) = &mut d.health {
        h.max_hp += extra * rule.extra_tile_hp;
    }
    if let Some(c) = &mut d.cost {
        c.wood += extra * rule.extra_tile_cost.wood;
        c.stone += extra * rule.extra_tile_cost.stone;
        c.food += extra * rule.extra_tile_cost.food;
        c.gold += extra * rule.extra_tile_cost.gold;
    }
    if let Some(g) = &mut d.garrison {
        g.capacity += extra * rule.extra_garrison_per_tile;
    }
    Some(d)
}
