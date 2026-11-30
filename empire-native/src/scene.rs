use anyhow::{ensure, Context, Result};
use bytemuck::{Pod, Zeroable};
use serde::Deserialize;
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::{Path, PathBuf};

#[path = "scene/live.rs"]
mod live;
#[path = "scene/terrain.rs"]
mod terrain;
pub use live::LiveSnapshot;
use terrain::{HeightGrid, Heights};

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Vertex {
    pub position: [f32; 3],
    pub normal: [f32; 3],
    pub uv: [f32; 2],
    pub color: [f32; 4],
    pub joints: [u16; 4],
    pub weights: [f32; 4],
    pub uv1: [f32; 2],
    pub tangent: [f32; 4],
}
const _: () = assert!(std::mem::size_of::<Vertex>() == 96);

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Instance {
    pub position_scale: [f32; 4],
    pub yaw_team: [f32; 4],
    pub palette: u32,
    pub pad: [u32; 3],
}
const _: () = assert!(std::mem::size_of::<Instance>() == 48);

#[derive(Deserialize)]
pub struct Material {
    #[serde(default)]
    pub pennant: bool,
    #[serde(default)]
    pub terrain: bool,
    pub color: [f32; 4],
    pub emissive: [f32; 3],
    pub roughness: f32,
    pub metalness: f32,
    pub alpha_cutoff: f32,
    pub team: bool,
    pub double_sided: bool,
    pub normal_scale: f32,
    pub ao_strength: f32,
    pub uv_sets: [u32; 4],
    pub base_texture: Option<u32>,
    pub normal_texture: Option<u32>,
    pub orm_texture: Option<u32>,
    pub emissive_texture: Option<u32>,
}

#[derive(Clone, Deserialize)]
pub struct Draw {
    pub first_index: u32,
    pub index_count: u32,
    pub first_instance: u32,
    pub instance_count: u32,
    pub material: u32,
    pub bounds_min: [f32; 3],
    pub bounds_max: [f32; 3],
}

#[derive(Deserialize)]
struct Actor {
    #[serde(default)]
    y_offset: f32,
    x: f32,
    z: f32,
    yaw: f32,
    scale: f32,
    team: [f32; 3],
    phase: f32,
    clip: Option<usize>,
    track: Option<Vec<f32>>,
    #[serde(default)]
    ground: bool,
}

#[derive(Deserialize)]
struct Clip {
    first: usize,
    steps: usize,
    joints: usize,
    duration: f32,
}

#[derive(Deserialize)]
struct Manifest {
    live: Option<live::Catalog>,
    selected_ground_ring: Option<GroundRing>,
    format: u32,
    name: String,
    tick: u32,
    #[serde(rename = "stateHash")]
    state_hash: u32,
    #[serde(rename = "fixtureSha256")]
    fixture_sha256: String,
    #[serde(default = "frozen_terrain_variant")]
    terrain_variant: String,
    #[serde(rename = "sourceRevision")]
    source_revision: Option<String>,
    width: usize,
    height: usize,
    elevation: Vec<f32>,
    height_grid: Option<HeightGrid>,
    origin: [f32; 2],
    excursion: [f32; 2],
    camera_height: f32,
    camera_offset: [f32; 3],
    duration: f32,
    pose_interval: f32,
    vertex_count: usize,
    index_count: usize,
    animated_matrices: usize,
    entity_count: usize,
    actors: Vec<Actor>,
    clips: Vec<Clip>,
    draws: Vec<Draw>,
    materials: Vec<Material>,
    textures: Vec<String>,
    textures_clamp: Vec<bool>,
}

#[derive(Clone, Copy, Deserialize)]
pub struct GroundRing {
    #[serde(rename = "entityId")]
    entity_id: Option<u32>,
    pub center: [f32; 4],
    pub right: [f32; 4],
    pub forward: [f32; 4],
    pub ink: [f32; 4],
    pub influence: [f32; 4],
}

type Matrix = [[f32; 4]; 4];
const IDENTITY: Matrix = [
    [1., 0., 0., 0.],
    [0., 1., 0., 0.],
    [0., 0., 1., 0.],
    [0., 0., 0., 1.],
];

pub struct Scene {
    live: Option<live::World>,
    pub selected_ground_ring: Option<GroundRing>,
    pub asset_root: PathBuf,
    pub name: String,
    pub tick: u32,
    pub state_hash: u32,
    pub fixture_sha256: String,
    pub terrain_variant: String,
    pub source_revision: Option<String>,
    pub entity_count: usize,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    pub draws: Vec<Draw>,
    pub materials: Vec<Material>,
    pub textures: Vec<PathBuf>,
    pub textures_clamp: Vec<bool>,
    pub instances: Vec<Instance>,
    pub bones: Vec<Matrix>,
    pub camera_offset: [f32; 3],
    pub camera_height: f32,
    pub sun_target: [f32; 3],
    pub duration: f32,
    origin: [f32; 2],
    excursion: [f32; 2],
    pose_interval: f32,
    heights: Heights,
    actors: Vec<Actor>,
    moving: Vec<usize>,
    clips: Vec<Clip>,
    baked: Vec<Matrix>,
}

fn frozen_terrain_variant() -> String {
    "frozen-render-comparison".to_owned()
}

fn read_array<T: Pod>(reader: &mut impl Read, count: usize) -> Result<Vec<T>> {
    let mut result = vec![T::zeroed(); count];
    reader.read_exact(bytemuck::cast_slice_mut(&mut result))?;
    Ok(result)
}

impl Scene {
    pub fn load(dir: &Path) -> Result<Self> {
        Self::load_mode(dir, false)
    }
    pub fn load_live(dir: &Path) -> Result<Self> {
        Self::load_mode(dir, true)
    }
    fn load_mode(dir: &Path, live: bool) -> Result<Self> {
        let manifest = dir.join("scene.json");
        let raw: Manifest = serde_json::from_reader(BufReader::new(
            File::open(&manifest).with_context(|| format!("opening {}", manifest.display()))?,
        ))?;
        ensure!(
            raw.format == 1,
            "Unsupported native scene format {}",
            raw.format
        );
        ensure!(
            live == raw.live.is_some(),
            "Scene mode and packaged model catalog disagree"
        );
        ensure!(
            raw.width > 0
                && raw.height > 0
                && raw.width.checked_mul(raw.height) == Some(raw.elevation.len()),
            "Malformed elevation grid"
        );
        ensure!(
            raw.duration > 0. && raw.pose_interval > 0.,
            "Invalid recording duration"
        );
        ensure!(
            raw.textures_clamp.len() == raw.textures.len(),
            "Missing sampler settings"
        );
        let file = File::open(dir.join("scene.bin"))?;
        let expected = raw.vertex_count as u128 * 96
            + raw.index_count as u128 * 4
            + raw.animated_matrices as u128 * 64;
        ensure!(
            expected == file.metadata()?.len() as u128,
            "scene.bin size disagrees with scene.json"
        );
        let mut reader = BufReader::new(file);
        let vertices = read_array(&mut reader, raw.vertex_count)?;
        let indices = read_array(&mut reader, raw.index_count)?;
        let baked = read_array(&mut reader, raw.animated_matrices)?;
        for draw in &raw.draws {
            ensure!(
                u64::from(draw.first_index) + u64::from(draw.index_count) <= indices.len() as u64
                    && u64::from(draw.first_instance) + u64::from(draw.instance_count)
                        <= raw.actors.len() as u64
                    && (draw.material as usize) < raw.materials.len(),
                "Invalid draw batch"
            );
        }
        for clip in &raw.clips {
            ensure!(
                clip.steps > 0
                    && clip.duration > 0.
                    && clip.joints > 0
                    && clip.first as u128 + (clip.steps as u128 + 1) * clip.joints as u128
                        <= baked.len() as u128,
                "Invalid animation palette range"
            );
        }
        if let Some(grid) = &raw.height_grid {
            ensure!(
                grid.width > 0
                    && grid.height > 0
                    && grid.step > 0.
                    && grid.width.checked_mul(grid.height) == Some(grid.values.len()),
                "Invalid authored height lattice"
            );
        }
        let heights_data = raw
            .height_grid
            .as_ref()
            .map_or(raw.elevation.as_slice(), |g| &g.values);
        let heights = Heights {
            range: [
                heights_data.iter().copied().fold(0., f32::min),
                heights_data.iter().copied().fold(0., f32::max),
            ],
            width: raw.width,
            height: raw.height,
            elevation: raw.elevation,
            grid: raw.height_grid,
        };
        let mut instances = Vec::with_capacity(raw.actors.len());
        let mut bones = vec![IDENTITY];
        let mut moving = Vec::new();
        for (id, actor) in raw.actors.iter().enumerate() {
            let mut palette = 0;
            if let Some(index) = actor.clip {
                let clip = raw.clips.get(index).context("Unknown animation clip")?;
                palette = u32::try_from(bones.len())?;
                bones.resize(bones.len() + clip.joints, IDENTITY);
            }
            if let Some(track) = actor.track.as_ref() {
                ensure!(
                    track.len() >= 3 && track.len() % 3 == 0,
                    "Invalid actor track"
                );
            }
            if actor.track.is_some() || actor.clip.is_some() {
                moving.push(id);
            }
            let y = if actor.ground {
                0.
            } else {
                heights.sample(actor.x, actor.z)
            };
            instances.push(Instance {
                position_scale: [actor.x, y + actor.y_offset, actor.z, actor.scale],
                yaw_team: [actor.yaw, actor.team[0], actor.team[1], actor.team[2]],
                palette,
                pad: [0; 3],
            });
        }
        let sun_target = [
            raw.origin[0] + raw.excursion[0] * 0.5,
            0.,
            raw.origin[1] + raw.excursion[1] * 0.5,
        ];
        let mut scene = Self {
            live: raw
                .live
                .map(|catalog| live::World::new(catalog, raw.selected_ground_ring))
                .transpose()?,
            selected_ground_ring: raw.selected_ground_ring,
            asset_root: dir.to_path_buf(),
            name: raw.name,
            tick: raw.tick,
            state_hash: raw.state_hash,
            fixture_sha256: raw.fixture_sha256,
            terrain_variant: raw.terrain_variant,
            source_revision: raw.source_revision,
            entity_count: raw.entity_count,
            vertices,
            indices,
            materials: raw.materials,
            textures: raw.textures.iter().map(|p| dir.join(p)).collect(),
            textures_clamp: raw.textures_clamp,
            draws: raw.draws,
            instances,
            bones,
            camera_offset: raw.camera_offset,
            camera_height: raw.camera_height,
            duration: raw.duration,
            origin: raw.origin,
            excursion: raw.excursion,
            sun_target,
            pose_interval: raw.pose_interval,
            heights,
            actors: raw.actors,
            clips: raw.clips,
            moving,
            baked,
        };
        scene.sample(0.);
        Ok(scene)
    }

    pub fn camera_target(&self, seconds: f32) -> [f32; 3] {
        let t = (1. - (seconds / self.duration * std::f32::consts::TAU).cos()) * 0.5;
        let x = self.origin[0] + self.excursion[0] * t;
        let z = self.origin[1] + self.excursion[1] * t;
        [x, self.heights.interpolate(x, z, None), z]
    }

    pub fn sample(&mut self, seconds: f32) {
        self.sample_frame(seconds, false);
    }
    pub fn sample_frame(&mut self, seconds: f32, capture: bool) {
        if let Some(world) = &mut self.live {
            world.sample(
                &self.heights,
                &self.clips,
                &self.baked,
                &mut self.instances,
                &mut self.bones,
                capture,
            );
            return;
        }
        let step = seconds.rem_euclid(self.duration) / self.pose_interval;
        for &id in &self.moving {
            let actor = &self.actors[id];
            let instance = &mut self.instances[id];
            if let Some(track) = &actor.track {
                let last = track.len() / 3 - 1;
                let current = (step.floor() as usize).min(last) * 3;
                let next = (current + 3).min(last * 3);
                let t = step.fract();
                let x = track[current] + (track[next] - track[current]) * t;
                let z = track[current + 1] + (track[next + 1] - track[current + 1]) * t;
                let angle = track[next + 2] - track[current + 2];
                instance.position_scale[..3].copy_from_slice(&[x, self.heights.sample(x, z), z]);
                instance.yaw_team[0] = track[current + 2] + angle.sin().atan2(angle.cos()) * t;
            }
            if let Some(index) = actor.clip {
                let clip = &self.clips[index];
                clip.sample(
                    seconds + actor.phase,
                    &self.baked,
                    &mut self.bones[instance.palette as usize..],
                );
            }
        }
    }
}

impl Clip {
    fn sample(&self, time: f32, baked: &[Matrix], bones: &mut [Matrix]) {
        let frame = time.rem_euclid(self.duration) / self.duration * self.steps as f32;
        let lower = (frame.floor() as usize).min(self.steps - 1);
        let t = frame - lower as f32;
        let start = self.first + lower * self.joints;
        for (j, dest) in bones.iter_mut().take(self.joints).enumerate() {
            let (a, b) = (&baked[start + j], &baked[start + j + self.joints]);
            for c in 0..4 {
                for r in 0..4 {
                    dest[c][r] = a[c][r] + (b[c][r] - a[c][r]) * t;
                }
            }
        }
    }
}
