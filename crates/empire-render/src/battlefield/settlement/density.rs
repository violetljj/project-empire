//! Isolated CPU check on the actual layout and mesh-generation functions.
//! Excludes scene I/O, prefab spawning, terrain upload and rendering.
use super::*;
use empire_contracts::map::TerrainType;
use std::time::Instant;

#[test]
#[ignore = "development benchmark: run dense_street_refresh --ignored --nocapture"]
fn dense_street_refresh() {
    for side in [8usize, 16, 24] {
        let mut map = tests::valley();
        map.height = 128;
        map.width = 128;
        map.elevation = vec![1; 128 * 128];
        map.terrain = vec![TerrainType::Grass; 128 * 128];
        let mut image = blank(&map);
        let mut cache = stamps::Stamps::default();
        let mut paint = Paint {
            cache: Some(&mut cache),
            map: &map,
            pixels: image.data.as_mut().unwrap(),
        };
        let plots: Vec<_> = (0..side * side)
            .map(|n| {
                let kind = match n % 11 {
                    0 => "market",
                    1 | 2 => "granary",
                    _ => "house",
                };
                let mut p = Plot::new(kind, 0, n as u32, 1.);
                p.ward = true;
                p
            })
            .collect();
        let lots: Vec<_> = plots
            .iter()
            .enumerate()
            .map(|(i, p)| {
                let at = Transform::from_xyz(
                    8. + 4. * (i % side) as f32,
                    0.,
                    8. + 4. * (i / side) as f32,
                );
                Lot::new(Entity::from_raw_u32(i as u32).unwrap(), p, &at, true)
            })
            .collect();
        let fixed: Vec<_> = (0..1500)
            .map(|i| (Vec2::new((i % 125) as f32, 109. + (i / 125) as f32), 0.6))
            .collect();
        let mut samples = vec![];
        for _ in 0..7 {
            paint.cache.as_mut().unwrap().begin(false);
            let t = Instant::now();
            paint.pixels.fill(0);
            let roads = streets(&mut paint, &lots, &fixed);
            let t1 = Instant::now();
            let mut batch = MeshBuilder::default();
            for &l in &lots {
                thresholds::edge(l, &paint, Some(&mut batch));
                courts::furnish(l, &paint, &lots, &mut batch);
            }
            let t2 = Instant::now();
            let shore = banks::grow(&paint, &lots, &mut batch, &mut banks::Shore::default());
            thresholds::weather(&mut paint, &lots);
            let t3 = Instant::now();
            let us = |t: std::time::Duration| t.as_micros();
            samples.push((
                us(t3 - t),
                us(t1 - t),
                us(t2 - t1),
                us(t3 - t2),
                roads.len(),
                batch.len() + shore.as_ref().map_or(0, MeshBuilder::len),
            ));
            std::hint::black_box((roads, batch));
        }
        samples.sort_unstable();
        println!(
            "density: {} lots; us (total, streets, yards, banks+weather, links, tris) {:?}",
            side * side,
            samples[3]
        );
    }
}
