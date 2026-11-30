use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TileRect {
    pub x: i32,
    pub y: i32,
    pub width: i32,
    pub height: i32,
}

impl TileRect {
    pub fn tiles(self) -> impl Iterator<Item = (i32, i32)> {
        (self.y..self.y + self.height)
            .flat_map(move |y| (self.x..self.x + self.width).map(move |x| (x, y)))
    }

    pub fn contains(self, other: Self) -> bool {
        self.x <= other.x
            && self.y <= other.y
            && self.x + self.width >= other.x + other.width
            && self.y + self.height >= other.y + other.height
    }
}

/// Single-cell queries retain track order. Multi-cell queries deduplicate and return IDs in order.
#[derive(Default)]
pub struct BuildingTiles {
    entries: BTreeMap<(i32, i32), Vec<u32>>,
    footprints: BTreeMap<u32, TileRect>,
}

impl BuildingTiles {
    pub fn track(&mut self, id: u32, rect: TileRect) {
        if self.footprints.get(&id) == Some(&rect) {
            return;
        }
        self.untrack(id);
        self.footprints.insert(id, rect);
        for tile in rect.tiles() {
            self.entries.entry(tile).or_default().push(id);
        }
    }

    pub fn untrack(&mut self, id: u32) {
        let Some(rect) = self.footprints.remove(&id) else {
            return;
        };
        for tile in rect.tiles() {
            let ids = self.entries.get_mut(&tile).expect("tracked footprint");
            let index = ids
                .iter()
                .position(|tracked| *tracked == id)
                .expect("tracked building");
            ids.remove(index);
            if ids.is_empty() {
                self.entries.remove(&tile);
            }
        }
    }

    pub fn at(&self, x: i32, y: i32) -> &[u32] {
        self.entries.get(&(x, y)).map_or(&[], Vec::as_slice)
    }

    pub fn within(&self, rect: TileRect) -> Vec<u32> {
        rect.tiles()
            .flat_map(|(x, y)| self.at(x, y).iter().copied())
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect()
    }
}
