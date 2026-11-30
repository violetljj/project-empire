// Diffuse environment from the sky shader in 7ff0871's battle-lighting.ts.
// Cosine-convolve the sky into nine spherical harmonic coefficients once.
use glam::Vec3;
use std::f32::consts::PI;
use std::sync::OnceLock;

fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}
fn radiance(dir: Vec3, sun: Vec3) -> Vec3 {
    let mu = dir.dot(sun);
    let height = dir.y.max(0.);
    let zenith =
        Vec3::new(0.10, 0.28, 0.66) + Vec3::new(0.05, 0.11, 0.22) * (0.75 * (1. + mu * mu));
    let horizon =
        Vec3::new(0.74, 0.82, 0.92).lerp(Vec3::new(1.58, 1.12, 0.64), smooth(-0.35, 0.82, mu));
    let lower = Vec3::new(0.42, 0.64, 0.95).lerp(horizon, (-7.5 * height).exp());
    let mut sky = zenith.lerp(lower, (-2.9 * height).exp());
    let x = dir.x / (height + 0.22);
    let z = dir.z / (height + 0.22);
    let pattern = (x * 2.1 + (z * 1.7).sin()).sin() * (z * 1.9 - x * 0.8).cos();
    let band = smooth(0.15, 0.82, 0.5 + 0.5 * pattern)
        * smooth(0.04, 0.28, height)
        * (1. - smooth(0.55, 0.92, height));
    let cloud =
        Vec3::new(0.55, 0.64, 0.78).lerp(Vec3::new(1.75, 1.46, 1.08), smooth(-0.2, 0.75, mu));
    sky = sky.lerp(cloud, band * 0.55);
    let earth =
        Vec3::new(0.11, 0.10, 0.065).lerp(Vec3::new(0.34, 0.28, 0.17), smooth(-0.9, -0.06, dir.y));
    sky = earth.lerp(sky, smooth(-0.14, 0.02, dir.y));
    let s = mu.max(0.);
    sky += Vec3::new(2.45, 1.82, 1.02) * s.powi(12) + Vec3::new(5.4, 4.35, 2.95) * s.powi(180);
    sky += Vec3::new(28., 23.5, 16.8) * smooth(0.9982, 0.99975, s);
    sky + Vec3::new(0.32, 0.52, 0.82) * (-mu).max(0.).powi(4) * smooth(0.05, 0.45, height)
}
pub fn diffuse() -> [[f32; 4]; 9] {
    static COEFFICIENTS: OnceLock<[[f32; 4]; 9]> = OnceLock::new();
    *COEFFICIENTS.get_or_init(|| {
        let mut result = [Vec3::ZERO; 9];
        let sun = Vec3::new(-39., 33., 25.).normalize();
        let basis_scale = [
            0.282095, 0.488603, 0.488603, 0.488603, 1.092548, 1.092548, 0.315392, 1.092548,
            0.546274,
        ];
        // For irradiance divided by pi the SH band factors are 1, 2/3, 1/4.
        let kernel = [1., 2. / 3., 2. / 3., 2. / 3., 0.25, 0.25, 0.25, 0.25, 0.25];
        let count = 8192;
        for i in 0..count {
            let y = 1. - 2. * (i as f32 + 0.5) / (count as f32);
            let radius = (1. - y * y).sqrt();
            let (sin, cos) = (i as f32 * 2.3999632).sin_cos();
            let (x, z) = (cos * radius, sin * radius);
            let sky = radiance(Vec3::new(x, y, z), sun);
            let basis = [
                1.,
                x,
                y,
                z,
                x * y,
                y * z,
                3. * z * z - 1.,
                x * z,
                x * x - y * y,
            ];
            for j in 0..9 {
                result[j] += sky
                    * (basis[j]
                        * basis_scale[j]
                        * basis_scale[j]
                        * kernel[j]
                        * (4. * PI / count as f32));
            }
        }
        result.map(|rgb| rgb.extend(0.).to_array())
    })
}
