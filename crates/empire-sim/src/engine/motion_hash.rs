use super::Entity;
use crate::math::StateHasher;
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
        for n in [-1, -1, 0] {
            h.write_int(n)
        }
    }
    h.write_int(e.facing_milli_deg);
    let name = serde_json::to_value(e.formation).expect("formation wire name");
    h.write_string(name.as_str().expect("string enum"));
    h.write_int(e.waypoints.len() as i32);
    for p in &e.waypoints {
        h.write_int(p.x);
        h.write_int(p.y);
    }
    if let Some(m) = &e.motion_hash {
        words(h, &m.march_and_recovery)
    } else {
        // Absent JS checkpoint compares equal to waypoints[0] on an empty route.
        for n in [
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
            i32::from(e.waypoints.is_empty()),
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
        ] {
            h.write_int(n)
        }
    }
}
