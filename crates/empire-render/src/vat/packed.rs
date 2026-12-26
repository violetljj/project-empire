//! Lossless layout shared by the portable reader and the battlefield.
//! The two dictionaries deliberately have independent numbering. A seam
//! can share an animation column iff BOTH complete trajectory IDs agree.
use bevy::prelude::*;
use std::collections::HashMap;

#[derive(Asset, TypePath)]
pub struct PackedBake {
    #[dependency]
    pub positions: Handle<Image>,
    #[dependency]
    pub normals: Handle<Image>,
    pub layout: PackedLayout,
}

pub struct PackedLayout {
    pub width: usize,
    pub height: usize,
    pub source_width: usize,
    pub frames: usize,
    /// Baked vertex index -> x | (first frame's y << 16).
    pub columns: Vec<u32>,
}

impl PackedLayout {
    /// Returns the upload layout and one source slot per output column.
    /// Select representatives in mesh order, NOT hash iteration order.
    /// Do this before expansion, so padding and discarded duplicates
    /// never allocate pixels, even for the first frame of a new unit.
    pub fn new(
        width: usize,
        frames: usize,
        count: usize,
        p_ids: &[u16],
        n_ids: &[u16],
    ) -> Option<(Self, Vec<usize>)> {
        if width == 0
            || width > 16384
            || frames == 0
            || frames > 65535
            || count == 0
            || count > 1 << 20
            || p_ids.len() != n_ids.len()
            || p_ids.len() != count.div_ceil(width) * width
        {
            return None;
        }
        let mut first = HashMap::with_capacity(count);
        let mut sources = Vec::with_capacity(count);
        let mut columns = Vec::with_capacity(count);
        for i in 0..count {
            columns.push(*first.entry((p_ids[i], n_ids[i])).or_insert_with(|| {
                sources.push(i);
                (sources.len() - 1) as u32
            }));
        }

        // Keep the fewest lanes, but shrink the row pitch. Even one extra
        // vertex in the last lane used to cost another full-width strip.
        let lanes = sources.len().div_ceil(width);
        let pitch = sources
            .len()
            .div_ceil(lanes)
            .next_multiple_of(128)
            .min(width);
        let height = lanes.checked_mul(frames)?;
        if height > 65535 {
            return None;
        }
        for id in &mut columns {
            let i = *id as usize;
            *id = (((i / pitch) * frames) << 16 | (i % pitch)) as u32;
        }
        let layout = Self {
            width: pitch,
            height,
            source_width: width,
            frames,
            columns,
        };
        Some((layout, sources))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn independent_dictionaries_keep_sharp_edges_and_ignore_tail_padding() {
        let (layout, selected) = PackedLayout::new(
            4,
            31,
            7,
            &[3, 3, 4, 3, 4, 7, 7, 7],
            &[1, 2, 1, 1, 1, 1, 2, 0],
        )
        .expect("valid dictionaries");
        assert_eq!(selected, [0, 1, 2, 5, 6]);
        assert_eq!(layout.columns, [0, 1, 2, 0, 2, 3, 31 << 16]);
        assert_eq!((layout.width, layout.height), (4, 62));
    }

    #[test]
    fn a_short_last_lane_stays_within_the_source_texture() {
        let mut p: Vec<u16> = (0..16467).collect();
        p.resize(20480, 0);
        let (layout, _) = PackedLayout::new(4096, 355, 16467, &p, &p).expect("five lanes");
        assert_eq!((layout.width, layout.height), (3328, 1775));
        for (i, coord) in layout.columns.iter().enumerate() {
            assert_eq!(coord & 65535, (i % 3328) as u32);
            assert_eq!(coord >> 16, (i / 3328 * 355) as u32);
        }
    }

    #[test]
    fn reject_metadata_mismatch_instead_of_addressing_an_unrelated_track() {
        for args in [(0, 3, 2), (2, 0, 2), (2, 3, 0), (2, 3, 3), (1, 40000, 2)] {
            assert!(PackedLayout::new(args.0, args.1, args.2, &[0, 1], &[0, 1]).is_none());
        }
        assert!(PackedLayout::new(2, 3, 2, &[1, 2], &[1]).is_none());
    }
}
