use super::Entity;
use crate::math::{FixedHashInts, StateHasher};

static NO_DEPLOYMENT: FixedHashInts = FixedHashInts::new(&[-1, -1, 0]);
static NO_MARCH: [FixedHashInts; 2] = [no_march(false), no_march(true)];

const fn no_march(waypoints_empty: bool) -> FixedHashInts {
    // Absent JS checkpoint compares equal to waypoints[0] on an empty route.
    FixedHashInts::new(&[
        -1,
        -1,
        0,
        -1,
        -1,
        0,
        0,
        0,
        0,
        -1,
        -1,
        0,
        -1,
        0,
        waypoints_empty as i32,
        -1,
        0,
        0,
        -1,
        -1,
        -1,
        -1,
        0,
        0,
        0,
        0,
        0,
        -1,
        -1,
    ])
}
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub enum HashWord {
    Int(i32),
    Text(String),
}
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct MotionHash {
    pub deployment: Vec<HashWord>,
    pub march_and_recovery: Vec<HashWord>,
}
fn words(h: &mut StateHasher, v: &[HashWord]) {
    for w in v {
        match w {
            HashWord::Int(i) => h.write_int(*i),
            HashWord::Text(s) => h.write_string(s),
        }
    }
}
pub fn write(h: &mut StateHasher, e: &Entity) {
    if let Some(m) = &e.motion_hash {
        words(h, &m.deployment)
    } else {
        NO_DEPLOYMENT.write(h);
    }
    h.write_int(e.facing_milli_deg);
    super::hash::tag(h, e.formation);
    h.write_int(e.waypoints.len() as i32);
    for p in &e.waypoints {
        h.write_int(p.x);
        h.write_int(p.y);
    }
    if let Some(m) = &e.motion_hash {
        words(h, &m.march_and_recovery)
    } else {
        NO_MARCH[usize::from(e.waypoints.is_empty())].write(h);
    }
}
