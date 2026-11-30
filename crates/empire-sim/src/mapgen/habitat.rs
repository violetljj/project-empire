use super::*;
fn tree(id: &str) -> bool {
    matches!(
        id,
        "oak_tree" | "pine_tree" | "palm_tree" | "bamboo_grove" | "sakura_tree"
    )
}
fn grazes(id: &str) -> bool {
    matches!(id, "sheep" | "deer" | "wild_boar")
}
fn ore(id: &str) -> bool {
    matches!(
        id,
        "gold_mine" | "stone_mine" | "rich_gold_mine" | "rich_stone_mine"
    )
}
pub(super) fn has_habitat(id: &str) -> bool {
    tree(id)
        || grazes(id)
        || ore(id)
        || matches!(
            id,
            "berry_bush" | "desert_lion" | "brown_bear" | "gray_wolf"
        )
}
impl Board<'_> {
    fn relief(&self, t: i32) -> i32 {
        self.neighbors(t)
            .map(|n| (self.elevation[n] - self.elevation[t]).abs())
            .max()
            .unwrap_or(0)
    }
    pub fn habitat_score(&self, id: &str, t: i32) -> i32 {
        if !(0..self.terrain.len()).contains(&t) {
            return -1;
        }
        let g = self.terrain[t];
        if matches!(g, Dirt | DeepWater | ShallowWater) {
            return -1;
        }
        let green = matches!(g, Grass | Meadow);
        if id == "berry_bush" {
            return if green && self.relief(t) == 0 { 4 } else { -1 };
        }
        if ore(id) {
            return if g == Rock {
                6
            } else if self.neighbors(t).any(|n| self.terrain[n] == Rock) {
                5
            } else if self.elevation[t] > 1 || self.relief(t) == 1 {
                3
            } else {
                1
            };
        }
        if tree(id) {
            if self.relief(t) > 1 {
                return -1;
            }
            return match id {
                "pine_tree" if g == Snow || green && self.elevation[t] > 1 => 4,
                "pine_tree" if green => 2,
                "palm_tree"
                    if matches!(
                        self.template.biome.as_str(),
                        "archipelago" | "desert" | "desert_oasis"
                    ) && (green || g == Sand) =>
                {
                    3
                }
                "pine_tree" | "palm_tree" => -1,
                _ if green => 3,
                _ => -1,
            };
        }
        if grazes(id) || matches!(id, "brown_bear" | "gray_wolf") {
            return if green {
                4
            } else if g == Snow && id != "sheep" {
                2
            } else {
                -1
            };
        }
        if id == "desert_lion" {
            return if g == Sand {
                4
            } else if green {
                2
            } else {
                -1
            };
        }
        0
    }
    pub fn can_settle(&self, id: &str, t: i32) -> bool {
        if !(0..self.terrain.len()).contains(&t)
            || matches!(self.terrain[t], Dirt | DeepWater | ShallowWater)
        {
            return false;
        }
        if id == "berry_bush" {
            return self.relief(t) == 0;
        }
        !tree(id) || self.relief(t) <= 1
    }
    pub fn bed_resource(&mut self, id: &str, t: i32) {
        if ore(id) {
            self.terrain[t] = Rock;
        } else if (id == "berry_bush" || (tree(id) || grazes(id)) && self.habitat_score(id, t) < 0)
            && !matches!(self.terrain[t], Grass | Meadow)
        {
            self.terrain[t] = Meadow;
        }
    }
    pub fn blend_resource_beds(&mut self) {
        let mut grain = SeededRng::new(self.seed as u32).fork(8);
        for p in &self.placements {
            let ore = ore(&p.def_id);
            if !ore && p.def_id != "berry_bush" {
                continue;
            }
            let center = p.tile_y * self.w + p.tile_x;
            for dy in -2..=2 {
                for dx in -2..=2 {
                    let d = dx * dx + dy * dy;
                    if d == 0 || d > if ore { 4 } else { 2 } {
                        continue;
                    }
                    let (x, y) = (p.tile_x + dx, p.tile_y + dy);
                    let t = y * self.w + x;
                    if x < 0
                        || x >= self.w
                        || y < 0
                        || y >= self.h
                        || self.occupied[t]
                        || self.blocked[t]
                        || self.elevation[t] != self.elevation[center]
                    {
                        continue;
                    }
                    if grain.next_int(0, 15) >= if d == 1 { 10 } else { 4 } {
                        continue;
                    }
                    if ore && matches!(self.terrain[t], Grass | Meadow | Sand | Snow) {
                        self.terrain[t] = Rock;
                    }
                    if !ore && !matches!(self.terrain[t], Dirt | DeepWater | ShallowWater | Rock) {
                        self.terrain[t] = Meadow;
                    }
                }
            }
        }
    }
}
