use super::{Clip, Draw, GroundRing, Heights, Instance, Matrix, Scene, IDENTITY};
use anyhow::{ensure, Context, Result};
use serde::Deserialize;
use std::collections::{BTreeMap, HashMap};
use std::time::Instant;

#[cfg(test)]
#[path = "live_tests.rs"]
mod tests;

#[derive(Clone, Debug, Deserialize)]
pub struct LiveEntity {
    pub id: u32,
    pub model: String,
    #[serde(rename = "defId")]
    pub def_id: String,
    pub kind: String,
    pub action: String,
    pub x: f32,
    pub z: f32,
    pub yaw: f32,
    pub team: i32,
}

#[derive(Clone, Debug, Default, Deserialize)]
pub struct LiveSnapshot {
    pub entities: Vec<LiveEntity>,
    pub removed: Vec<u32>,
    #[serde(rename = "fogRgba")]
    pub fog_rgba: Option<String>,
}

#[derive(Deserialize)]
struct Primitive {
    first_index: u32,
    index_count: u32,
    material: u32,
}

impl Primitive {
    fn draw(&self, start: u32, count: u32, bounds: ([f32; 3], [f32; 3])) -> Draw {
        Draw {
            first_index: self.first_index,
            index_count: self.index_count,
            material: self.material,
            first_instance: start,
            instance_count: count,
            bounds_min: bounds.0,
            bounds_max: bounds.1,
        }
    }
}

#[derive(Deserialize)]
struct Flag {
    offset: [f32; 3],
    scale: f32,
    yaw: f32,
    primitive: Primitive,
}

#[derive(Deserialize)]
struct Template {
    id: String,
    key: String,
    primitives: Vec<Primitive>,
    animations: BTreeMap<String, usize>,
    scale: f32,
    radius: f32,
    bottom: f32,
    top: f32,
    flag: Option<Flag>,
}

impl Template {
    fn clip(&self, action: &str) -> Option<usize> {
        let name = match action {
            "moving" | "fleeing" | "patrolling" | "returning" => "walk",
            "attacking" => "attack",
            "gathering" => "gather",
            "building" | "repairing" => "build",
            _ => "idle",
        };
        self.animations
            .iter()
            .find(|(key, _)| key.contains(name))
            .or_else(|| self.animations.iter().find(|(key, _)| key.contains("idle")))
            .or_else(|| self.animations.first_key_value())
            .map(|(_, index)| *index)
    }
}

#[derive(Deserialize)]
pub(super) struct Catalog {
    templates: Vec<Template>,
    teams: Vec<[f32; 3]>,
    neutral: [f32; 3],
}

type Batch = (usize, i32, i32);
const CELL: f32 = 16.;

struct Member {
    model: usize,
    fallback: bool,
    clip: Option<usize>,
    mobile: bool,
    previous: [f32; 3],
    latest: [f32; 3],
    changed: Instant,
    team: [f32; 3],
    instance: usize,
}

impl Member {
    fn group(&self) -> Batch {
        (
            self.model,
            (self.latest[0] / CELL).floor() as i32,
            (self.latest[1] / CELL).floor() as i32,
        )
    }
    fn pose(&self, time: Instant) -> [f32; 3] {
        let t = (time.saturating_duration_since(self.changed).as_secs_f32() * 20.).min(1.);
        let [x, z, yaw] = self.previous;
        let turn = self.latest[2] - yaw;
        [
            x + (self.latest[0] - x) * t,
            z + (self.latest[1] - z) * t,
            yaw + turn.sin().atan2(turn.cos()) * t,
        ]
    }
}

pub(super) struct World {
    catalog: Catalog,
    models: HashMap<String, usize>,
    families: HashMap<String, usize>,
    members: HashMap<u32, Member>,
    moving: Vec<u32>,
    selected: Option<GroundRing>,
    /// Visual time advances only as real simulation snapshots arrive.
    ticks: u64,
    updated: Instant,
    missing: usize,
}

impl World {
    pub(super) fn new(catalog: Catalog, selected: Option<GroundRing>) -> Result<Self> {
        let mut models = HashMap::new();
        let mut families = HashMap::new();
        for (index, template) in catalog.templates.iter().enumerate() {
            ensure!(
                !template.primitives.is_empty(),
                "Empty live model {}",
                template.id
            );
            models.insert(template.id.clone(), index);
            families.entry(template.key.clone()).or_insert(index);
        }
        for name in ["villager", "house", "stone_mine"] {
            ensure!(
                families.contains_key(name),
                "Live catalog lacks fallback family {name}"
            );
        }
        Ok(Self {
            catalog,
            models,
            families,
            selected,
            members: HashMap::new(),
            moving: Vec::new(),
            ticks: 0,
            updated: Instant::now(),
            missing: 0,
        })
    }

    fn resolve(&self, entity: &LiveEntity) -> (usize, bool) {
        if let Some(index) = self.models.get(&entity.model) {
            return (*index, false);
        }
        let fallback = match entity.kind.as_str() {
            "unit" => "villager",
            "building" => "house",
            _ => "stone_mine",
        };
        (
            *self
                .families
                .get(&entity.def_id)
                .unwrap_or(&self.families[fallback]),
            true,
        )
    }

    fn apply(&mut self, delta: &LiveSnapshot, reset: bool, instances: &mut [Instance]) -> bool {
        let now = Instant::now();
        self.updated = now;
        if reset {
            self.members.clear();
            self.missing = 0;
            self.ticks = 0;
        } else {
            self.ticks += 1;
        }
        let mut rebuild = reset;
        for id in &delta.removed {
            if let Some(member) = self.members.remove(id) {
                self.missing -= usize::from(member.fallback);
                rebuild = true;
            }
        }
        for e in &delta.entities {
            let (model, fallback) = self.resolve(e);
            let pose = [e.x, e.z, e.yaw];
            let team = self
                .catalog
                .teams
                .get(e.team as usize)
                .copied()
                .unwrap_or(self.catalog.neutral);
            let clip = self.catalog.templates[model].clip(&e.action);
            let mobile = e.kind == "unit" || clip.is_some();
            if let Some(m) = self.members.get_mut(&e.id) {
                self.missing = self.missing - usize::from(m.fallback) + usize::from(fallback);
                m.fallback = fallback;
                let old_group = m.group();
                let was_mobile = m.mobile;
                // A stopped or changing soldier finishes the preceding move without
                // snapping backwards if several authoritative ticks arrive together.
                if m.latest != pose {
                    m.previous = m.pose(now);
                    m.latest = pose;
                    m.changed = now;
                    if !mobile {
                        rebuild = true;
                    }
                }
                if m.team != team || m.clip != clip || m.model != model {
                    rebuild = true;
                }
                m.team = team;
                m.model = model;
                m.clip = clip;
                m.mobile = mobile;
                rebuild |= old_group != m.group() || was_mobile != mobile;
                // Outside rebuilds the live bones, mesh, team and draw slots stay intact.
                if !rebuild {
                    instances[m.instance].yaw_team[1..].copy_from_slice(&team);
                }
            } else {
                self.missing += usize::from(fallback);
                self.members.insert(
                    e.id,
                    Member {
                        model,
                        fallback,
                        clip,
                        mobile,
                        previous: pose,
                        latest: pose,
                        changed: now,
                        team,
                        instance: 0,
                    },
                );
                rebuild = true;
            }
        }
        rebuild
    }

    fn rebuild(
        &mut self,
        heights: &Heights,
        clips: &[Clip],
        instances: &mut Vec<Instance>,
        draws: &mut Vec<Draw>,
        bones: &mut Vec<Matrix>,
    ) {
        // Grouped across all visible/remembered entities, independent of camera position.
        // A roster edit only rebuilds draw ranges; immutable GLB geometry stays on the GPU.
        let mut groups = BTreeMap::<Batch, Vec<u32>>::new();
        for (&id, m) in &self.members {
            groups.entry(m.group()).or_default().push(id);
        }
        draws.truncate(1);
        instances.truncate(1);
        bones.truncate(1);
        self.moving.clear();
        for ((model, _, _), mut ids) in groups {
            ids.sort_unstable();
            let template = &self.catalog.templates[model];
            let start = instances.len() as u32;
            let mut low = [f32::MAX; 3];
            let mut high = [f32::MIN; 3];
            for id in &ids {
                let m = self.members.get_mut(id).unwrap();
                let [x, z, yaw] = m.latest;
                let y = heights.sample(x, z);
                let palette = if let Some(clip) = m.clip {
                    let first = bones.len() as u32;
                    bones.resize(bones.len() + clips[clip].joints, IDENTITY);
                    first
                } else {
                    0
                };
                if m.mobile {
                    self.moving.push(*id);
                }
                m.instance = instances.len();
                instances.push(Instance {
                    position_scale: [x, y, z, template.scale],
                    yaw_team: [yaw, m.team[0], m.team[1], m.team[2]],
                    palette,
                    pad: [0; 3],
                });
                // Mobile members can travel throughout this spatial bin between rebuilds.
                let (x0, x1, z0, z1) = if m.mobile {
                    let (_, cx, cz) = m.group();
                    let x0 = (cx as f32) * CELL;
                    let z0 = (cz as f32) * CELL;
                    (
                        x0.min(m.previous[0]),
                        (x0 + CELL).max(m.previous[0]),
                        z0.min(m.previous[1]),
                        (z0 + CELL).max(m.previous[1]),
                    )
                } else {
                    (x, x, z, z)
                };
                let r = template.radius;
                low[0] = low[0].min(x0 - r);
                high[0] = high[0].max(x1 + r);
                low[2] = low[2].min(z0 - r);
                high[2] = high[2].max(z1 + r);
                low[1] = low[1].min(if m.mobile { heights.range[0] } else { y } + template.bottom);
                high[1] = high[1].max(if m.mobile { heights.range[1] } else { y } + template.top);
            }
            let count = ids.len() as u32;
            draws.extend(
                template
                    .primitives
                    .iter()
                    .map(|p| p.draw(start, count, (low, high))),
            );
            if let Some(flag) = &template.flag {
                let start = instances.len() as u32;
                for id in &ids {
                    let m = &self.members[id];
                    let [x, z, yaw] = m.latest;
                    let (s, c) = yaw.sin_cos();
                    let [dx, dy, dz] = flag.offset;
                    instances.push(Instance {
                        position_scale: [
                            x + c * dx + s * dz,
                            heights.sample(x, z) + dy,
                            z - s * dx + c * dz,
                            flag.scale,
                        ],
                        yaw_team: [yaw + flag.yaw, m.team[0], m.team[1], m.team[2]],
                        palette: 0,
                        pad: [0; 3],
                    });
                }
                low[0] -= 2.;
                low[2] -= 2.;
                high[0] += 2.;
                high[2] += 2.;
                high[1] += 3.;
                draws.push(flag.primitive.draw(start, count, (low, high)));
            }
        }
    }

    pub(super) fn sample(
        &self,
        heights: &Heights,
        clips: &[Clip],
        baked: &[Matrix],
        instances: &mut [Instance],
        bones: &mut [Matrix],
        capture: bool,
    ) {
        let now = Instant::now();
        let time = self.ticks as f32 * 0.05
            + if capture {
                0.
            } else {
                now.duration_since(self.updated).as_secs_f32().min(0.05)
            };
        for &id in &self.moving {
            let m = &self.members[&id];
            let i = &mut instances[m.instance];
            let [x, z, yaw] = if capture { m.latest } else { m.pose(now) };
            i.position_scale[..3].copy_from_slice(&[x, heights.sample(x, z), z]);
            i.yaw_team[0] = yaw;
            if let Some(index) = m.clip {
                clips[index].sample(
                    time + (id % 37) as f32 / 37.,
                    baked,
                    &mut bones[i.palette as usize..],
                );
            }
        }
    }
}

impl Scene {
    pub fn is_live(&self) -> bool {
        self.live.is_some()
    }
    pub fn map_size(&self) -> (u32, u32) {
        (self.heights.width as u32, self.heights.height as u32)
    }
    pub fn live_counts(&self) -> (usize, usize) {
        self.live
            .as_ref()
            .map_or((0, 0), |w| (w.members.len(), w.missing))
    }
    pub fn update_live(&mut self, delta: &LiveSnapshot, reset: bool) -> Result<bool> {
        let world = self
            .live
            .as_mut()
            .context("Live state sent to a recorded scene")?;
        let changed = world.apply(delta, reset, &mut self.instances);
        if changed {
            world.rebuild(
                &self.heights,
                &self.clips,
                &mut self.instances,
                &mut self.draws,
                &mut self.bones,
            );
            self.selected_ground_ring = world.selected.filter(|ring| {
                ring.entity_id
                    .is_some_and(|id| world.members.contains_key(&id))
            });
        }
        Ok(changed)
    }
}
