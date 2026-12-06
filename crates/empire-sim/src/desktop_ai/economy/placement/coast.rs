use super::{Plot, Sites, TerrainType, board_index};

impl Sites<'_> {
    /// A dock needs dry access for the constructor and a free deep-water launch tile.
    pub(super) fn coastal_site(&self, plot: Plot) -> bool {
        let free = |x, y| {
            board_index(self.view, x, y)
                .is_some_and(|i| !self.geometry().occupied[i] && !self.view.is_bridge_tile(x, y))
        };
        let mut water = false;
        let mut land = false;
        let mut launch = false;
        let (mut low, mut high) = (i32::MAX, i32::MIN);
        for (x, y) in plot.footprint() {
            if !free(x, y) || !self.view.is_visible(x, y) {
                return false;
            }
            match self.view.tile_terrain(x, y) {
                Some(TerrainType::ShallowWater | TerrainType::DeepWater) => water = true,
                Some(TerrainType::Rock) | None => return false,
                Some(_) => land = true,
            }
            let Some(elevation) = self.view.tile_elevation(x, y) else {
                return false;
            };
            low = low.min(elevation);
            high = high.max(elevation);
        }
        if !water || high > 1 || high - low > 1 {
            return false;
        }
        for y in plot.y - 1..=plot.y + plot.height {
            for x in plot.x - 1..=plot.x + plot.width {
                if (plot.x..plot.x + plot.width).contains(&x)
                    && (plot.y..plot.y + plot.height).contains(&y)
                    || !free(x, y)
                {
                    continue;
                }
                match self.view.tile_terrain(x, y) {
                    Some(TerrainType::DeepWater) => launch = true,
                    Some(TerrainType::ShallowWater | TerrainType::Rock) | None => {}
                    Some(_) => land = true,
                }
            }
        }
        land && launch
    }
}
