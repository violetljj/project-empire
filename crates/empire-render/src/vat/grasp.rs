//! Author an extra curl around the actual moving knuckles at mesh upload.
//! The low 24 bits still identify the original VAT sample. Upper bits are
//! side, opposing digit and six bits of flexion; no new vertex stream.
use bevy::{gltf::GltfSkin, mesh::VertexAttributeValues, prelude::*};

const LIMIT: usize = 1 << 24;

#[derive(Clone, Copy)]
struct Point {
    id: usize,
    position: Vec3,
    influence: f32,
}

#[derive(Default)]
struct Hand {
    digits: Vec<Point>,
    thumb: Vec<Point>,
    palm: Vec<Point>,
}

fn center(points: &[Point]) -> Vec3 {
    points.iter().map(|p| p.position).sum::<Vec3>() / points.len() as f32
}

fn ramp(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

// Use the centres of two bands, not a single most distant corner of
// the little finger. The latter makes the whole grip drift sideways.
fn bands(points: &[Point], palm: Vec3, axis: Vec3) -> Option<(usize, usize, f32, f32)> {
    let d = |p: &Point| (p.position - palm).dot(axis);
    let low = points.iter().map(d).fold(f32::INFINITY, f32::min);
    let high = points.iter().map(d).fold(f32::NEG_INFINITY, f32::max);
    let span = high - low;
    if !(0.009..0.11).contains(&span) {
        return None;
    }
    let mid = center(points);
    let closest = |u: f32| {
        let target = mid + axis * (low + span * u - (mid - palm).dot(axis));
        points
            .iter()
            .min_by(|a, b| {
                a.position
                    .distance_squared(target)
                    .total_cmp(&b.position.distance_squared(target))
            })
            .map(|p| p.id)
    };
    Some((closest(0.17)?, closest(0.88)?, low, span))
}

impl Hand {
    fn fit(&self, ids: &mut [u32], offset: u32, side: u32) -> Option<UVec4> {
        // The fully closed polearm gloves are rigid Palm islands around
        // a measured channel. Never squeeze them a second time.
        if self.digits.len() < 8 || self.thumb.len() < 4 || self.palm.is_empty() {
            return None;
        }
        let palm = center(&self.palm);
        let axis = (center(&self.digits) - palm).try_normalize()?;
        let opposition = (center(&self.thumb) - palm).try_normalize()?;
        let fingers = bands(&self.digits, palm, axis)?;
        // On a rein or lance hand the thumb is already folded flat.
        // The pad-to-palm ray measures its thickness, not its length.
        // Use the knuckle direction for the two bands in that case.
        let (opposition, thumb) = match bands(&self.thumb, palm, opposition) {
            Some(b) if b.3 >= 0.012 => (opposition, b),
            _ => (axis, bands(&self.thumb, palm, axis)?),
        };
        for (index, points, dir, (_, _, lo, len)) in [
            (0, &self.digits, axis, fingers),
            (1, &self.thumb, opposition, thumb),
        ] {
            for p in points {
                let reach = ((p.position - palm).dot(dir) - lo) / len;
                let amount = ramp((reach - 0.06) / 0.77) * p.influence;
                if amount > 0.01 {
                    let code = side << 7 | index << 6 | (amount * 63.).round() as u32;
                    ids[p.id] |= code << 24;
                }
            }
        }
        let refs = [fingers.0, fingers.1, thumb.0, thumb.1];
        Some(UVec4::from_array(refs.map(|i| offset + i as u32)))
    }
}

/// Both rider and infantry parts use the joint names, not the culture,
/// which side of the screen the hand is on, or a guessed skin colour.
pub(super) fn fit(
    source: &Mesh,
    gltf: &Gltf,
    skin: &GltfSkin,
    offset: u32,
    vat: &mut Mesh,
) -> Option<[UVec4; 2]> {
    let VertexAttributeValues::Float32x3(points) = source.attribute(Mesh::ATTRIBUTE_POSITION)?
    else {
        return None;
    };
    let VertexAttributeValues::Uint16x4(joints) = source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)?
    else {
        return None;
    };
    let VertexAttributeValues::Float32x4(weights) =
        source.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT)?
    else {
        return None;
    };
    if offset as usize + points.len() >= LIMIT {
        return None;
    }
    let mut slots = vec![None; skin.joints.len()];
    for (name, node) in &gltf.named_nodes {
        let Some((group, side)) = name.split_once('.') else {
            continue;
        };
        let slot = match group {
            "Fingers" => 0,
            "Thumb" => 1,
            "Palm" => 2,
            // When there is no separate palm the wrist can also own a
            // weapon. Use the forearm instead of averaging in its blade.
            "Fore" => 3,
            _ => continue,
        };
        if let Some(i) = skin.joints.iter().position(|n| n == node) {
            slots[i] = Some((usize::from(side == "L"), slot));
        }
    }
    let mut hands = [Hand::default(), Hand::default()];
    let mut forearms = [Vec::new(), Vec::new()];
    for (id, ((indices, w), position)) in joints.iter().zip(weights).zip(points).enumerate() {
        let mut best = 0;
        for j in 1..4 {
            if w[j] > w[best] {
                best = j;
            }
        }
        let Some((side, group)) = *slots.get(indices[best] as usize)? else {
            continue;
        };
        let point = Point {
            id,
            position: Vec3::from(*position),
            influence: w[best].clamp(0., 1.),
        };
        match group {
            0 => hands[side].digits.push(point),
            1 => hands[side].thumb.push(point),
            2 => hands[side].palm.push(point),
            _ => forearms[side].push(point),
        }
    }
    let VertexAttributeValues::Uint32(ids) = vat.attribute_mut(super::ATTRIBUTE_VAT_ID)? else {
        return None;
    };
    let mut pads = [UVec4::ZERO; 2];
    for (i, mut hand) in hands.into_iter().enumerate() {
        if hand.palm.is_empty() && !hand.digits.is_empty() {
            let knuckles = center(&hand.digits);
            hand.palm.extend(
                forearms[i]
                    .iter()
                    .copied()
                    .filter(|p| p.position.distance_squared(knuckles) < 0.095 * 0.095),
            );
        }
        if let Some(pad) = hand.fit(ids, offset, i as u32) {
            pads[i] = pad;
        }
    }
    Some(pads)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flat_rider_thumb_uses_its_length_not_its_thickness() {
        let points = |first: usize, z| {
            (0..12)
                .map(|i| Point {
                    id: first + i,
                    position: Vec3::new(0., i as f32 * 0.003, z),
                    influence: 1.,
                })
                .collect()
        };
        let hand = Hand {
            palm: points(24, 0.),
            thumb: points(12, 0.019),
            digits: (0..12)
                .map(|i| Point {
                    id: i,
                    position: Vec3::new(0., 0.03 + i as f32 * 0.003, 0.),
                    influence: 1.,
                })
                .collect(),
        };
        let mut ids: Vec<_> = (0..36).collect();
        let pads = hand.fit(&mut ids, 0, 0).expect("rider grip");
        assert!(pads.z < pads.w);
    }

    #[test]
    fn curl_follows_the_digits_without_rewriting_texture_coordinates() {
        let point = |id, y, z| Point {
            id,
            position: Vec3::new(0., y, z),
            influence: 1.,
        };
        let hand = Hand {
            palm: vec![point(20, 0., 0.)],
            digits: (0..10)
                .map(|i| point(i, -0.01 - i as f32 * 0.004, 0.))
                .collect(),
            thumb: (10..20).map(|i| point(i, 0., i as f32 * 0.003)).collect(),
        };
        let mut ids: Vec<_> = (300..321).collect();
        let pads = hand.fit(&mut ids, 300, 1).expect("two digit groups");
        assert!(pads.x < pads.y && pads.z < pads.w);
        assert_eq!(ids[9] >> 24, 191);
        assert_eq!(ids[19] >> 24, 255);
        assert_eq!(ids[0], 300);
        assert_eq!(ids[20], 320);
        for (i, sample) in ids.iter().enumerate() {
            assert_eq!(sample & 0x00ff_ffff, i as u32 + 300);
        }
        assert!(Hand::default().fit(&mut ids, 300, 0).is_none());
    }
}
