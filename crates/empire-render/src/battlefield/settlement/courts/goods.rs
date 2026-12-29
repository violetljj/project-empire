//! Goods in the street-side yards. All dimensions are local to the court.
use super::*;
use std::f32::consts::TAU;

impl Court {
    pub(super) fn sacks(&self, out: &mut MeshBuilder) {
        for i in 0..6 {
            let x = (i % 3) as f32 * 0.39 - 0.48 + self.noise(i + 3) * 0.064;
            let z = if i < 3 { 0.128 } else { -0.183 };
            let height = 0.399 + self.noise(41 + i) * 0.288;
            let sack = LINEN * (0.69 + self.noise(28 + i) * 0.198);
            let lean = self.noise(44 + i) * 0.119 - 0.041;
            // Grain weights the belly; gathers deepen towards a bound,
            // flared mouth. A dipped cap, not a spike above the tie.
            let rings = [
                (0., 0.134, sack * 0.57),
                (0.153, 0.178, sack * 0.80),
                (0.38, 0.184, sack * 0.98),
                (0.622, 0.154, sack),
                (0.783, 0.082, sack * 0.93),
                (0.823, 0.052, OAK * 0.69),
                (0.865, 0.054, OAK * 1.31),
                (0.933, 0.066, sack),
                (1., 0.086, sack * 1.09),
            ];
            let top = self.point(x + lean, 0.911 * height - 0.033, z);
            out.surface::<10>(rings.len(), true, Some((top, sack * 0.41)), |k, j| {
                let (t, radius, tint) = rings[j];
                let a = TAU * k as f32 / 10. + i as f32;
                let (s, c) = a.sin_cos();
                let fold = (a * 4. - t + 0.37 * i as f32).cos() * (0.025 + 0.137 * t * t);
                let radius = radius * (1. + fold);
                let y = height * t - 0.033 + if j == 8 { fold * 0.094 } else { 0. };
                let p = self.point(x + radius * c + lean * t * t, y, z + radius * s * 0.88);
                (p, tint * (1. + fold * 0.83))
            });
        }
    }

    pub(super) fn greengrocery(&self, out: &mut MeshBuilder) {
        // Four fruit on the boards support one on top. Leave a gap
        // between trays for the foot of the parasol.
        for (i, dye) in [HERB, GOLD, MADDER].into_iter().enumerate() {
            let x = (i as f32 - 1.) * 0.535;
            for j in 0_u32..5 {
                let n = j + i as u32 * 5 + 93;
                let (u, y, v) = match j {
                    0 => (-0.103, 0.43, -0.111),
                    1 => (0.105, 0.43, -0.093),
                    2 => (-0.096, 0.43, 0.091),
                    3 => (0.105, 0.43, 0.111),
                    _ => (self.noise(n) * 0.057 - 0.026, 0.559, 0.008),
                };
                let col = dye * (0.98 + self.noise(n + 16) * 0.18);
                let r = 0.093 + self.noise(n + 33) * 0.015;
                let h = r * [2.02, 1.94, 1.75][i];
                out.produce(self.point(x + u, y, v), r * self.scale, h, n as f32, col);
            }
        }
        let x = if self.noise(2) > 0.5 { 0.28 } else { -0.28 };
        self.stake(out, x, -0.165, 1.433, 0.027);
        let dye = if self.noise(78) > 0.5 { MADDER } else { INDIGO };
        let peak = self.point(x, 1.405, -0.165);
        for panel in 0..10 {
            let col = if panel % 2 == 0 { LINEN } else { dye };
            // Keep the joins crisp; share vertices within each linen gore.
            out.surface::<5>(5, false, Some((peak, col * 0.88)), |i, row| {
                let u = i as f32 * 0.25;
                let (s, c) = ((panel as f32 + u) * TAU / 10.).sin_cos();
                let swag = 4. * u * (1. - u);
                let (r, y, tint) = [
                    (0.57, 1.093 - 0.052 * swag, col * 0.58 + GOLD * 0.36),
                    (0.574, 1.116 - 0.042 * swag, col * 0.77),
                    (0.579, 1.157 - 0.018 * swag, col),
                    (0.405, 1.27 - 0.02 * swag, col * 1.075),
                    (0.176, 1.361 - 0.009 * swag, col * 1.035),
                ][row];
                let r = r * (1. - 0.023 * swag);
                let p = self.point(x + c * r, y + s * r * 0.149, -0.165 + s * r);
                (p, tint * (0.94 + 0.069 * swag))
            });
        }
    }
}
