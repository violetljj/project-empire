//! Compose in map space before adding the grass scan. The fourth plate is a
//! wash under the turf, NOT a second classification of the map: the regular
//! road, rock, forest, building and water weights will still cut through it.
//! Curves are evaluated just once per map, never per fragment.
use super::{LIMIT, SCALE};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;

fn slope(lo: f32, hi: f32, x: f32) -> f32 {
    let u = ((x - lo) / (hi - lo)).clamp(0., 1.);
    u * u * (3. - 2. * u)
}
fn band(d: f32, w: f32) -> f32 {
    1. - slope(0., w, d.abs())
}
fn cell(x: f32) -> f32 {
    x - x.floor()
}

// Geometry and soil share a drawing. The returned coordinates are in
// tiles, centred on the map. Planting samples only the exposed crests.
pub(in crate::battlefield) fn phase(map: &MapDocument) -> f32 {
    (map.seed.rem_euclid(251) as f32 / 251. - 0.5) * 1.7
}

pub(in crate::battlefield) fn oxbow(Vec2 { x, y }: Vec2, season: f32) -> (f32, f32) {
    let curl = 0.47 * (x * 0.47 + y * 0.21).sin() + 1.9 * (x * 0.19 + season).sin();
    let loop_x = x + 3.3 * (y * 0.23).sin();
    let arc = 4.57 * (x * 0.13 + season).sin() + 0.10 * loop_x;
    let bar = y - arc + 0.49 * curl - 2.4 * (0.27 * loop_x - 0.16 * y).cos();
    (bar, curl)
}

pub(in crate::battlefield) fn gust_front(Vec2 { x, y }: Vec2, season: f32, spring: f32) -> (f32, f32, f32) {
    let bend = 3.5 * (x * 0.157 + season).sin() + 2.5 * (x * 0.083 + y * 0.147).sin();
    let gust = 0.44 * (y * 0.82 + x * 0.59).sin();
    let water = spring + gust + 0.33 * (bend * 0.7).sin();
    let lane = y * 0.91 - x * 0.45 + bend + 0.84 * gust + 3.11 * band(water, 7.8);
    (lane, bend, water)
}

pub(in crate::battlefield) fn furrow(Vec2 { x, y }: Vec2, season: f32) -> (f32, f32, f32) {
    let u = x + 0.25 * y + 1.58 * (y * 0.134).sin() + season;
    let v = y - 0.35 * x + 2.74 * (x * 0.10 + 0.91).sin();
    let lot = (u / 19.7).floor();
    let v = v + 4.71 * lot + 1.72 * (u * 0.16).sin();
    (u, v, lot)
}

struct Site {
    // Centred on the real map. Keep the scale of a furrow in tiles rather
    // than stretching the drawing when the player chooses a larger lobby.
    p: Vec2,
    half: f32,
    season: f32,
    water: f32,
    trees: f32,
    rock: f32,
    road: f32,
}
impl Site {
    // Only colour a shoulder that actually borders a road. A carving
    // cannot manufacture a path, ford, mineral vein or obstacle.
    fn verge(&self, feature: f32) -> f32 {
        let fibre = (self.p.x * 1.13 - self.p.y * 0.71 + self.season).sin();
        let margin = band(self.road - 1.07 + 0.18 * fibre, 0.84);
        margin * (1. - slope(0.75, 4.8, feature))
    }

    // Dark enclosing pine slopes. Two long shafts of overhead daylight cut
    // diagonally through the saddle rather than lighting every trail equally.
    fn pass(&self) -> Vec3 {
        let Vec2 { x, y } = self.p;
        let path = x + 0.39 * y + 2.74 * (y * 0.156 + self.season).sin();
        let notch = band(path, 10.5) * 0.89 + band(path + 14.7, 5.2) * 0.64;
        let hill = slope(0.8, 8.8, self.rock);
        let open = slope(0.1, 5.6, self.trees);
        let window = 0.5 + 0.5 * (0.10 * y - 0.07 * x).cos();
        let sun = (notch + 0.54 * window).min(1.);
        let shade = Vec3::new(0.061, 0.198, 0.32);
        let fern = Vec3::new(0.264, 0.64, 0.54);
        let moss = Vec3::new(0.93, 1.02, 0.515);
        let light = fern.lerp(moss, sun.powi(2) * open);
        let apron = slope(0.3, 4.3, self.rock + 0.38 * (y + x).sin());
        let clear = shade.lerp(light, (0.35 * hill + 0.65 * sun) * open);
        // Pale grit ground from the pass, where the old road skirts a cliff.
        clear.lerp(Vec3::new(0.224, 0.313, 0.37), 0.78 * (1. - apron))
            .lerp(Vec3::new(0.95, 0.92, 0.67), self.verge(self.rock) * 0.55)
    }

    // Two old streams meander along the interfluve. The inside of each
    // bend traps straw and flecks of pale shell; the low swales stay green.
    fn flood(&self) -> Vec3 {
        let y = self.p.y;
        let (bar, curl) = oxbow(self.p, self.season);
        let shore = self.water + 0.41 * curl;
        let marsh = band(shore - 2.56, 3.47);
        let swale = band(bar, 2.63).max(band(shore - 4.5, 1.44) * 0.54);
        let beach = slope(-0.37, 0.65, (0.18 * self.p.x + 0.21 * y).sin() + 0.16 * curl);
        let high = band(bar + 2.77, 1.5) * beach;
        let strand = band(bar - 1.3, 0.57) * (1. - beach) * 0.47;
        let crown = band(y - 0.75 * curl, 9.) * slope(0.8, 5., self.water);
        let grass = Vec3::new(0.14, 0.49, 0.55).lerp(Vec3::new(0.48, 0.84, 0.67), crown);
        let sedge = grass.lerp(Vec3::new(0.069, 0.275, 0.36), swale.max(marsh));
        let sand = band(shore - 1.43, 1.34) * slope(-0.66, 0.52, curl);
        let strand = sedge.lerp(Vec3::new(1.29, 1.01, 0.64), sand.max(0.78 * high).max(strand))
            * (1. - 0.17 * band(bar - 1.47, 0.66));
        // Shell and silt churned into the dry apron of an actual ford.
        strand.lerp(Vec3::new(1.22, 1.10, 0.87), self.verge(self.water) * 0.55)
    }

    // A dry lake, not concentric outlines. Tilt the floor into the sun and
    // tear the last traces of salt into terraces as the rim rises.
    fn basin(&self) -> Vec3 {
        let Vec2 { x, y } = self.p;
        let phase = self.season;
        let stretch = Vec2::new(x * 0.94 + y * 0.18, y * 1.13);
        let r = stretch.length();
        let weave = 2.13 * (0.24 * x + phase + y * 0.063).sin()
            + 0.92 * (0.42 * y - 0.21 * x).sin()
            + 0.38 * (x * 0.97 + 0.29 * y).sin();
        let line = r - weave - self.half * 0.247;
        let exposed = 0.5 + 0.5 * (x * 0.146 - y * 0.22).sin();
        let gully = band(self.rock + 0.42 * weave, 6.54);
        let apron = Vec3::new(1.03, 0.711, 0.447).lerp(Vec3::new(0.5, 0.252, 0.161), gully);
        let pan = Vec3::new(1.16, 1.07, 0.87).lerp(Vec3::new(1.38, 1.27, 1.08), exposed);
        let clay = Vec3::new(1.29, 0.638, 0.323);
        let bowl = pan.lerp(clay, slope(-5., 1.3, line));
        let sand = bowl.lerp(apron, slope(0.22, 6.3, line));
        let salt = band(line + 2., 1.17).max(band(line - 2.34, 0.7) * 0.48);
        let step = band(line - 0.17, 0.81) * 0.22 + band(line - 5., 1.4) * 0.14;
        let scree = sand.lerp(Vec3::new(1.53, 1.42, 1.22), salt * 0.88) * (1. - step);
        scree.lerp(Vec3::new(0.69, 0.295, 0.124), self.verge(self.rock) * 0.53)
    }

    // Long asymmetric wind fronts wrap the water holes, part at each
    // spring and sweep back together several fields downwind.
    fn downs(&self) -> Vec3 {
        let y = self.p.y;
        let (lane, bend, water) = gust_front(self.p, self.season, self.water);
        let wave = cell(lane / 12.6);
        let rise = slope(0.18, 0.78, wave) * (1. - slope(0.78, 0.98, wave));
        let ridge = band(wave - 0.74, 0.116);
        let seedheads = band(wave - 0.59, 0.052) + 0.48 * band(wave - 0.44, 0.064);
        let low = Vec3::new(0.36, 0.344, 0.184);
        let flare = Vec3::new(1.41, 1.13, 0.52);
        let sun = 0.61 + 0.32 * (y * 0.16 + 0.33 * bend).cos();
        let dry = low.lerp(
            flare,
            (0.19 * sun + rise * 0.54 + 0.34 * ridge + seedheads * 0.21).min(1.),
        );
        let channel = band(lane - 3., 4.7).max(band(lane + 19., 3.4) * 0.87);
        let green = Vec3::new(0.225, 0.565, 0.39);
        let lee = dry.lerp(green, channel * 0.77);
        let lee_bank = water + 1.52 * (lane * 0.49).sin() + 0.94 * (self.p.x * 0.37).cos();
        let bank = (1. - slope(0.78, 5.6, lee_bank)) * (0.52 + 0.38 * sun);
        lee.lerp(Vec3::new(0.094, 0.482, 0.451), bank)
            .lerp(Vec3::new(0.38, 0.83, 0.59), self.verge(self.water) * 0.44)
    }

    // Longwater is cultivated. The narrow strips on either side of the royal
    // road bend into the river; paired headlands and a common direction of
    // tillage distinguish them from the random quadrats of a noise texture.
    fn demesne(&self) -> Vec3 {
        let Vec2 { x, y } = self.p;
        let (u, v, lot) = furrow(self.p, self.season);
        let boundary = cell(u / 19.7);
        let row = (v / 6.57).floor();
        let edge = cell(v / 6.57);
        let dye = cell(0.47 * row + 0.736 * lot + 0.38 * lot.sin() + 0.101 * self.season);
        let light = band(0.54 - boundary, 0.73);
        let orchard = Vec3::new(0.19, 0.51, 0.43);
        let wheat = Vec3::new(1.07, 0.849, 0.423);
        let hay = Vec3::new(0.572, 0.772, 0.455);
        let grain = orchard
            .lerp(hay, slope(0.1, 0.6, dye))
            .lerp(wheat, slope(0.62, 0.86, dye));
        let ditch = (1. - slope(0., 0.096, edge.min(1. - edge)))
            .max(1. - slope(0., 0.044, boundary.min(1. - boundary)));
        let stubble = (v * 5.74 + lot * 2.2).cos() * (0.071 + 0.105 * dye);
        let farm = grain * (0.92 + 0.13 * light + stubble - 0.42 * ditch + 0.12 * band(edge - 0.108, 0.08));
        let shore = self.water + 0.49 * (u * 0.68 + v * 0.23).cos() + 0.34 * (x + y * 0.544).sin();
        let marsh = Vec3::new(0.086, 0.371, 0.32).lerp(hay, slope(0.48, 6.7, shore));
        let open = slope(0.6, 4.41, self.trees) * slope(0.72, 3., self.road) * slope(2.19, 5.53, shore);
        let strips = marsh.lerp(farm, open * (0.69 + 0.17 * (v * 0.27 + u * 0.25).cos()))
            * (1. - 0.19 * band(shore - 2.4, 0.78));
        // Reddish brick chips end at the bridge road, not the entire river.
        strips.lerp(Vec3::new(0.99, 0.61, 0.39), self.verge(self.water) * 0.53)
    }

    // Six Rivers. Stranded sand bars lie along the *actual* banks of the
    // spokes. Behind them are narrow willow-coloured hollows and broad,
    // straw-coloured terraces. Never paint a radial stripe through a town.
    fn braid(&self) -> Vec3 {
        let Vec2 { x, y } = self.p;
        let drift = (0.23 * x + 0.15 * y + self.season).sin();
        let curl = (0.35 * y - 0.19 * x + 1.6 * drift).sin();
        let finger = (0.91 * x + 0.49 * y + curl).sin();
        let channel = self.water + 1.09 * drift + 0.63 * curl + 0.20 * finger;
        let berm = band(channel - 2.06, 1.57) * slope(-0.55, 0.81, curl + 0.29 * finger);
        let low = band(channel - 4.4, 1.86) * (0.47 + 0.29 * drift);
        let hollow = (1. - slope(0.3, 5.7, channel)).max(low);
        let forest = 1. - slope(0.46, 4.5, self.trees + 0.64 * curl);
        let ridge = (0.10 * x - 0.21 * y + self.season + 0.68 * drift).cos();
        let high = slope(-0.51, 0.83, ridge + 0.37 * curl + 0.11 * finger);
        let turf = Vec3::new(0.275, 0.56, 0.435).lerp(Vec3::new(0.87, 0.839, 0.454), high);
        let dale = turf.lerp(Vec3::new(0.099, 0.365, 0.39), hollow);
        let dune = dale.lerp(Vec3::new(1.28, 0.96, 0.553), berm);
        let shade = dune.lerp(Vec3::new(0.123, 0.28, 0.347), forest * 0.87);
        shade.lerp(Vec3::new(1.05, 0.768, 0.431), self.verge(self.water) * 0.64)
    }
}

pub(super) fn compose(map: &MapDocument, guides: &[u8], plate: &mut [u8]) {
    let (tint, opacity): (fn(&Site) -> Vec3, u8) = match map.template_id.as_str() {
        "blackwood_pass" => (Site::pass, 215),
        "twin_river_crossings" => (Site::flood, 206),
        "golden_basin_highlands" => (Site::basin, 224),
        "grass_sea" => (Site::downs, 228),
        "longwater_demesne" => (Site::demesne, 203),
        "six_rivers" => (Site::braid, 216),
        _ => return,
    };
    let centre = Vec2::new(map.width as f32, map.height as f32) * 0.5;
    let width = map.width as usize * SCALE;
    let season = phase(map);
    let pixels = plate.as_chunks_mut::<4>().0;
    for (i, (out, d)) in pixels.iter_mut().zip(guides.as_chunks::<4>().0).enumerate() {
        let p = (Vec2::new((i % width) as f32, (i / width) as f32) + 0.5) / SCALE as f32 - centre;
        let distance = |k: usize| d[k] as f32 * (LIMIT / 255.);
        let site = Site {
            p,
            half: centre.min_element(),
            season,
            water: distance(0),
            trees: distance(1),
            rock: distance(2),
            road: distance(3),
        };
        let rgb = tint(&site) * (255. / 1.6);
        out.copy_from_slice(&[rgb.x as u8, rgb.y as u8, rgb.z as u8, opacity]);
    }
}

#[test]
fn the_land_tells_wet_ground_from_high_ground() {
    let mut site = Site {
        p: Vec2::new(4., 11.),
        half: 48.,
        season: 0.,
        water: 0.,
        trees: 11.,
        rock: 7.,
        road: 3.,
    };
    assert_eq!(site.verge(0.), 0.);
    site.road = 1.;
    assert!(site.verge(0.) > 0.8);
    assert_eq!(site.verge(9.), 0.);
    site.road = 3.;
    let spring = site.downs();
    let marsh = site.demesne();
    let hollow = site.braid();
    site.water = 18.;
    assert!(spring.x < site.downs().x && marsh.x < site.demesne().x);
    assert!(hollow.x < site.braid().x);
    let sun = site.pass();
    site.trees = 0.;
    assert!(site.pass().y < sun.y);
    for c in [
        site.pass(),
        site.flood(),
        site.downs(),
        site.basin(),
        site.demesne(),
        site.braid(),
    ] {
        assert!(c.min_element() > 0. && c.max_element() < 1.6);
    }
}
