use serde::Deserialize;

pub(super) struct Heights {
    pub(super) range: [f32; 2],
    pub(super) width: usize,
    pub(super) height: usize,
    pub(super) elevation: Vec<f32>,
    pub(super) grid: Option<HeightGrid>,
}

#[derive(Deserialize)]
pub(super) struct HeightGrid {
    pub(super) width: usize,
    pub(super) height: usize,
    pub(super) x0: f32,
    pub(super) z0: f32,
    pub(super) step: f32,
    pub(super) values: Vec<f32>,
}

impl Heights {
    pub(super) fn sample(&self, x: f32, z: f32) -> f32 {
        self.interpolate(x, z, self.grid.as_ref())
    }

    pub(super) fn interpolate(&self, x: f32, z: f32, mesh: Option<&HeightGrid>) -> f32 {
        let (width, height, data, x, z, scale) = if let Some(g) = mesh {
            (
                g.width,
                g.height,
                &g.values,
                (x - g.x0) / g.step,
                (z - g.z0) / g.step,
                1.,
            )
        } else {
            (
                self.width,
                self.height,
                &self.elevation,
                x - 0.5,
                z - 0.5,
                0.75,
            )
        };
        let tx = x.floor();
        let tz = z.floor();
        let fx = x - tx;
        let fz = z - tz;
        let tile = |dx: i32, dz: i32| {
            let x = (tx as i32 + dx).clamp(0, width as i32 - 1) as usize;
            let z = (tz as i32 + dz).clamp(0, height as i32 - 1) as usize;
            data[z * width + x] * scale
        };
        if mesh.is_some() {
            let (a, b, c, d) = (tile(0, 0), tile(1, 0), tile(0, 1), tile(1, 1));
            // Same diagonal (b to c) as the historical triangulated terrain.
            return if fx + fz <= 1. {
                a + fx * (b - a) + fz * (c - a)
            } else {
                d + (fx - 1.) * (d - c) + (fz - 1.) * (d - b)
            };
        }
        let lower = tile(0, 0) * (1. - fx) + tile(1, 0) * fx;
        let upper = tile(0, 1) * (1. - fx) + tile(1, 1) * fx;
        lower * (1. - fz) + upper * fz
    }
}
