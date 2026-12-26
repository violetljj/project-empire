//! Grade each tile once when the board is built. Stamping a single
//! footprint samples 8 points, each interpolating four tile centres.
//! Only those centres are cached; keep the exact triangle interpolation.
use super::{MapDocument, tile_height};
use std::{
    cell::RefCell,
    sync::{Arc, Weak},
};

struct Sheet {
    source: Weak<MapDocument>,
    levels: Box<[f32]>,
}

// The frame executor and map builder normally share a thread. Jobs on
// other workers and tools that borrow their own map use the direct path.
// No lock in the inner loop and no ownership of an old match's document.
thread_local! {
    static SHEET: RefCell<Option<Sheet>> = const { RefCell::new(None) };
}

pub(super) fn prepare(map: &Arc<MapDocument>) {
    let count = map.width as usize * map.height as usize;
    let levels = (0..count).map(|i| tile_height(map, i)).collect();
    SHEET.set(Some(Sheet {
        source: Arc::downgrade(map),
        levels,
    }));
}

#[inline]
pub(super) fn heights<const N: usize>(map: &MapDocument, indices: [usize; N]) -> [f32; N] {
    SHEET.with_borrow(|sheet| {
        // The Weak keeps the allocation's identity unique even after the
        // last Arc goes away. Arc::make_mut detaches it before any write.
        if let Some(sheet) = sheet
            && std::ptr::eq(sheet.source.as_ptr(), map)
        {
            indices.map(|index| sheet.levels[index])
        } else {
            indices.map(|index| tile_height(map, index))
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::ground_height;
    use empire_contracts::map::TerrainType::*;

    fn heights_on_banks(map: &MapDocument) -> Vec<u32> {
        (-3..=27)
            .flat_map(|z| {
                (-3..=37)
                    .map(move |x| ground_height(map, x as f32 * 0.125, z as f32 * 0.125).to_bits())
            })
            .collect()
    }

    #[test]
    fn exact_on_banks_and_seams_even_after_a_same_seed_reload_or_an_edit() {
        let mut map = Arc::new(MapDocument {
            format_version: 1,
            id: "ford".into(),
            name: String::new(),
            template_id: String::new(),
            seed: 1,
            width: 4,
            height: 3,
            elevation: vec![3, 2, 1, 1, 2, 1, 0, 0, 2, 1, 1, 1],
            terrain: vec![
                Rock,
                Grass,
                Grass,
                Grass,
                Grass,
                Grass,
                ShallowWater,
                DeepWater,
                Grass,
                Grass,
                Grass,
                Grass,
            ],
            player_starts: vec![],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        });
        let original = heights_on_banks(&map);
        prepare(&map);
        assert_eq!(Arc::strong_count(&map), 1);
        assert_eq!(original, heights_on_banks(&map));
        let same_seed = Arc::new((*map).clone());
        Arc::make_mut(&mut map).elevation[0] += 2;
        let changed = heights_on_banks(&map);
        assert_ne!(changed, original);
        prepare(&map);
        assert_eq!(changed, heights_on_banks(&map));
        assert_eq!(original, heights_on_banks(&same_seed));
        let worker = std::thread::spawn(move || heights_on_banks(&map));
        assert_eq!(worker.join().unwrap(), changed);
    }
}
