//! Desktop professions which deliberately share a base mesh in the content pack.
//! Keep the source silhouette but give the manor, hospice, pasture and curing
//! yard separate entrances and working space. Never reskin a dedicated model.
use super::{Kit, Site};
use bevy::prelude::Component;

#[derive(Component, Debug, Clone, Copy, Hash, Eq, PartialEq)]
pub(crate) enum Specialty {
    Manor,
    Hospice,
    Pasture,
    Curing,
}

impl Specialty {
    pub(crate) fn for_alias(id: &str, key: &str) -> Option<Self> {
        match (id, key) {
            ("estate_manor", "house") => Some(Self::Manor),
            ("aegis_hospital", "monastery") => Some(Self::Hospice),
            ("steppe_pasture", "farm") => Some(Self::Pasture),
            ("steppe_slaughter_site", "mill") => Some(Self::Curing),
            _ => None,
        }
    }

    pub(crate) fn base(self, original: String) -> (String, f32) {
        let preferred = match self {
            Self::Manor => "models/v2/v2_house_west_europe_tier3.glb",
            Self::Pasture => "models/v2/v2_ovoo_pasture_steppe_nomad.glb",
            _ => return (original, 1.),
        };
        if crate::actors::v2_exists(preferred) {
            (preferred.to_owned(), 1.)
        } else {
            // The shared field is 3×3 but the pasture plot is only 2×2.
            (original, if self == Self::Pasture { 2. / 3. } else { 1. })
        }
    }
    pub(super) fn build(self, k: &mut Kit, s: &Site) {
        const OAK: [f32; 3] = [0.171, 0.092, 0.037];
        const STONE: [f32; 3] = [0.315, 0.274, 0.215];
        const SLATE: [f32; 3] = [0.102, 0.119, 0.141];
        const FLAX: [f32; 3] = [0.63, 0.515, 0.336];
        const RUSSET: [f32; 3] = [0.332, 0.073, 0.034];
        match self {
            Self::Manor => {
                // A round dovecote and an open-sided rent porch.
                k.drum([-0.697, 0., 0.544], 0.224, 0.191, 1.244, 10, STONE);
                k.drum([-0.697, 1.244, 0.544], 0.239, 0.239, 0.173, 10, OAK);
                k.drum([-0.697, 1.417, 0.544], 0.283, 0.027, 0.48, 10, SLATE);
                for x in [0.139, 0.649] {
                    k.boxed([x, 0.363, 0.853], [0.069, 0.747, 0.064], OAK);
                }
                k.gable([0.394, 0.728, 0.647], 0.684, 0.581, 0.286, SLATE);
            }
            Self::Hospice => {
                // Twin pale infirmary porches and a dark timber bell arch.
                for x in [-0.839, 0.839] {
                    for dx in [-0.307, 0.307] {
                        k.boxed([x + dx, 0.396, 1.351], [0.073, 0.808, 0.083], OAK);
                    }
                    k.taper([x, 0.80, 0.946], [0.823, 1.017], [0.624, 0.669], 0.211, FLAX);
                    k.boxed([x, 0.728, 1.398], [0.794, 0.156, 0.042], RUSSET);
                }
                for x in [-0.176, 0.176] {
                    k.boxed([x, 0.658, 1.298], [0.064, 1.316, 0.067], OAK);
                }
                k.gable([0., 1.318, 1.298], 0.546, 0.34, 0.284, SLATE);
                k.drum([0., 1.019, 1.298], 0.125, 0.056, 0.286, 8, [0.466, 0.254, 0.063]);
            }
            Self::Pasture => {
                let (w, d) = (s.w, s.d);
                for side in [-1., 1.] {
                    for i in 0..4 {
                        k.boxed([side * w * 0.413, 0.228, d * (i as f32 * 0.257 - 0.385)], [0.064, 0.456, 0.063], OAK);
                    }
                    for y in [0.15, 0.354] {
                        k.boxed([side * w * 0.413, y, 0.], [0.045, 0.049, d * 0.81], OAK);
                    }
                }
                k.taper([-w * 0.18, 0.03, d * 0.389], [w * 0.321, 0.103], [w * 0.377, 0.205], 0.172, OAK);
                k.boxed([-w * 0.18, 0.196, d * 0.389], [w * 0.32, 0.019, 0.176], [0.093, 0.142, 0.145]);
            }
            Self::Curing => {
                // Open drying frames leave the weigh-in lane unobstructed.
                for x in [-0.774, 0.774] {
                    for z in [-0.351, 0.786] {
                        k.boxed([x, 0.623, z], [0.061, 1.246, 0.069], OAK);
                    }
                    k.boxed([x, 1.157, 0.214], [0.069, 0.06, 1.346], OAK);
                    for i in 0..4 {
                        let z = i as f32 * 0.269 - 0.197;
                        k.taper(
                            [x, 0.49 + i as f32 * 0.038, z],
                            [0.07, 0.205],
                            [0.052, 0.143],
                            0.666 - i as f32 * 0.038,
                            if i % 2 == 0 { FLAX } else { RUSSET },
                        );
                    }
                }
            }
        }
    }
}
