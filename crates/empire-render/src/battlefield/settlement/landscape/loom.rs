//! Continuous normals across a sewn or rounded surface. These go into
//! the existing courtyard mesh on rebuild, never through a new draw.
use super::*;

impl MeshBuilder {
    // Round shoulders and a recessed crown. Both types of fruit stand
    // batch their small goods into the enclosing settlement mesh.
    pub(in super::super) fn produce(&mut self, foot: Vec3, r: f32, h: f32, phase: f32, dye: Vec3) {
        let crown = foot + Vec3::Y * (0.9 * h);
        self.surface::<6>(3, true, Some((crown, dye * 0.84)), |i, j| {
            let (s, c) = (std::f32::consts::TAU * i as f32 / 6. + phase).sin_cos();
            let (radius, lift, gain) = [(0.62, 0., 0.58), (1., 0.46, 0.97), (0.66, 0.91, 1.17)][j];
            let p = foot + Vec3::new(c * radius * r, h * lift, s * radius * r);
            (p, dye * (gain + 0.064 * c))
        });
    }

    pub(in super::super) fn surface<const N: usize>(
        &mut self,
        rows: usize,
        wrapped: bool,
        cap: Option<(Vec3, Vec3)>,
        paint: impl Fn(usize, usize) -> (Vec3, Vec3),
    ) {
        let base = self.points.len();
        let mut stitch = |(p, colour): (Vec3, Vec3)| {
            let c = colour.clamp(Vec3::ZERO, Vec3::ONE);
            self.points.push(p.to_array());
            self.colours
                .push(LinearRgba::from(Srgba::rgb(c.x, c.y, c.z)).to_f32_array());
        };
        for j in 0..rows {
            for i in 0..N {
                stitch(paint(i, j));
            }
        }
        let top = base + rows * N;
        if let Some(point) = cap {
            stitch(point);
        }
        let at = |i| Vec3::from(self.points[i]);
        for j in 0..rows {
            for i in 0..N {
                let k = base + j * N + i;
                let left = if i > 0 {
                    k - 1
                } else if wrapped {
                    k + N - 1
                } else {
                    k
                };
                let right = if i + 1 < N {
                    k + 1
                } else if wrapped {
                    k + 1 - N
                } else {
                    k
                };
                let low = if j > 0 { k - N } else { k };
                let high = if j + 1 < rows {
                    k + N
                } else if cap.is_some() {
                    top
                } else {
                    k
                };
                let n = (at(high) - at(low))
                    .cross(at(right) - at(left))
                    .normalize_or(Vec3::Y);
                self.normals.push(n.to_array());
                if k == right {
                    continue;
                }
                let a = k as u32;
                let b = right as u32;
                if j + 1 < rows {
                    let c = a + N as u32;
                    let d = b + N as u32;
                    self.indices.extend([a, c, d, a, d, b]);
                } else if cap.is_some() {
                    self.indices.extend([a, top as u32, b]);
                }
            }
        }
        if cap.is_some() {
            self.normals.push(Vec3::Y.to_array());
        }
    }
}
