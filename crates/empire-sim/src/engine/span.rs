use empire_contracts::generated::EntityDef;
use std::collections::BTreeMap;
pub(super) type SpanDefs = BTreeMap<String, BTreeMap<(i32, i32), EntityDef>>;
pub(super) fn variant(base: &EntityDef, x: i32, y: i32) -> Option<EntityDef> {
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
