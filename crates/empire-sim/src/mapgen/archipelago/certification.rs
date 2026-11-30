use super::*;
fn check_treasure(
    b: &Board,
    components: &Grid<i32>,
    homes: &BTreeSet<i32>,
) -> Result<(), MapError> {
    let center = b.h / 2 * b.w + b.w / 2;
    let island = components[center];
    if b.terrain[center] == DeepWater || homes.contains(&island) {
        return Err(MapError::Layout("treasure island is not isolated".into()));
    }
    let treasure: Vec<_> = b
        .placements
        .iter()
        .filter(|p| {
            matches!(
                p.def_id.as_str(),
                "relic" | "sacred_site" | "rich_gold_mine" | "rich_stone_mine"
            )
        })
        .collect();
    let count = |id: &str| treasure.iter().filter(|p| p.def_id == id).count();
    let shrine = treasure
        .iter()
        .find(|p| p.def_id == "sacred_site")
        .ok_or_else(|| MapError::Layout("missing treasure island shrine".into()))?;
    if count("relic") < relic_count(b.starts.len())
        || count("rich_gold_mine") == 0
        || count("rich_stone_mine") == 0
    {
        return Err(MapError::Layout("missing treasure".into()));
    }
    let seen = b.reachable(shrine.tile_y * b.w + shrine.tile_x);
    for p in treasure {
        let t = p.tile_y * b.w + p.tile_x;
        let access = seen[t]
            || matches!(p.def_id.as_str(), "rich_gold_mine" | "rich_stone_mine")
                && b.neighbors(t)
                    .any(|n| seen[n] && (b.elevation[t] - b.elevation[n]).abs() <= 1);
        if components[t] != island || !access {
            return Err(MapError::Layout(format!(
                "unreachable treasure island {}",
                p.def_id
            )));
        }
    }
    if (0..seen.len()).any(|i| {
        seen[i]
            && b.elevation[i] <= 1
            && b.neighbors(i)
                .any(|n| !b.blocked[n] && b.terrain[n] == DeepWater)
    }) {
        Ok(())
    } else {
        Err(MapError::Layout(
            "treasure island has no accessible landing".into(),
        ))
    }
}
pub(in crate::mapgen) fn certify_archipelago(b: &Board) -> Result<(), MapError> {
    let (w, h, n) = (b.w, b.h, b.w * b.h);
    let mut components = Grid::new(n, 0);
    let (mut label, mut seas) = (0, 0);
    let mut q = vec![];
    for i in 0..n {
        if components[i] != 0 {
            continue;
        }
        let sea = b.terrain[i] == DeepWater;
        if sea {
            seas += 1;
        }
        label += 1;
        components[i] = label;
        q.clear();
        q.push(i);
        let mut k = 0;
        while k < q.len() {
            let t = q[k];
            k += 1;
            for n in b.neighbors(t) {
                if components[n] == 0 && (b.terrain[n] == DeepWater) == sea {
                    components[n] = label;
                    q.push(n);
                }
            }
        }
    }
    if seas != 1 {
        return Err(MapError::Layout("harbours do not share an open sea".into()));
    }
    let mut homes = BTreeSet::new();
    let dry = |t| !matches!(b.terrain[t], DeepWater | ShallowWater);
    for s in &b.starts {
        let tc = s.tile_y * w + s.tile_x;
        if !homes.insert(components[tc]) {
            return Err(MapError::Layout("land bridge between starts".into()));
        }
        for dy in -2..=1 {
            for dx in -2..=1 {
                let i = tc + dy * w + dx;
                if !dry(i) || b.elevation[i] != b.elevation[tc] {
                    return Err(MapError::Layout("uneven island TC".into()));
                }
            }
        }
        let seen = b.reachable(tc + 3 * w);
        let (mut left, mut right, mut top, mut bottom) = (s.tile_x, s.tile_x, s.tile_y, s.tile_y);
        for i in 0..n {
            if seen[i] {
                left = left.min(i % w);
                right = right.max(i % w);
                top = top.min(i / w);
                bottom = bottom.max(i / w);
            }
        }
        let mut farm = false;
        let mut launches = BTreeSet::new();
        'sites: for y in 2.max(top - 2)..=(h - 3).min(bottom + 2) {
            for x in 2.max(left - 2)..=(w - 3).min(right + 2) {
                if farm && launches.len() >= 8 {
                    break 'sites;
                }
                let i = y * w + x;
                let cells = || (-1..=1).flat_map(move |dy| (-1..=1).map(move |dx| i + dy * w + dx));
                if launches.len() < 8
                    && cells().all(|t| !b.blocked[t] && b.elevation[t] <= 1)
                    && cells().any(|t| !dry(t))
                {
                    let apron: Vec<_> = (-1..=1)
                        .flat_map(|d| [i - 2 * w + d, i + 2 * w + d, i + d * w - 2, i + d * w + 2])
                        .collect();
                    if cells().any(|t| seen[t] && dry(t))
                        || apron.iter().any(|&t| seen[t] && dry(t))
                    {
                        launches.extend(
                            apron
                                .into_iter()
                                .filter(|&t| b.terrain[t] == DeepWater && !b.blocked[t]),
                        );
                    }
                }
                if !farm && (x - s.tile_x).abs() <= 7 && (y - s.tile_y).abs() <= 7 && seen[i] {
                    farm = cells().all(|t| {
                        dry(t) && !b.occupied[t] && seen[t] && b.elevation[t] == b.elevation[i]
                    });
                }
            }
        }
        if !farm || launches.len() < 8 {
            return Err(MapError::Layout(format!(
                "island {}: farm {farm}, {} coastal launches",
                s.player_index,
                launches.len()
            )));
        }
    }
    check_treasure(b, &components, &homes)
}
