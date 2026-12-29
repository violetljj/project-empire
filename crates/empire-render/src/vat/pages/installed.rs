//! Only the authoring tree keeps PNG inputs. A portable install directly
//! carries .evat and .evp, and never needs or sees this development index.
use serde_json::Value;
use std::{fs, path::Path, sync::OnceLock, time::UNIX_EPOCH};

const INDEX: &str = ".desktop-cache/vat2/current.json";

fn lookup(index: &Value, key: &str, stamp: impl Fn(&str) -> Option<[u64; 2]>) -> Option<String> {
    let generation = index.get("generation")?.as_str()?;
    if index.get("version")?.as_u64()? != 1
        || generation.len() != 32
        || !generation.bytes().all(|v| v.is_ascii_hexdigit())
        || key.is_empty()
        || !key
            .bytes()
            .all(|v| v.is_ascii_alphanumeric() || b"_-".contains(&v))
    {
        return None;
    }
    let times = index.get("units")?.get(key)?.as_array()?;
    if times.len() != 3 {
        return None;
    }
    // Both images and the frame layout must be from this bake, even if
    // just one layer changed. The packer validates all pixels before publish.
    for (record, layer) in times
        .iter()
        .zip(["vat.json", "positions.png", "normals.png"])
    {
        let [len, modified] = stamp(layer)?;
        if record.get(0)?.as_u64()? != len || record.get(1)?.as_u64()? != modified {
            return None;
        }
    }
    Some(format!(
        ".desktop-cache/vat2/{generation}/vat/{key}/vat.json"
    ))
}

pub(super) fn cached(root: &Path, key: &str) -> Option<String> {
    static INDEX_DATA: OnceLock<Option<Value>> = OnceLock::new();
    let index = INDEX_DATA
        .get_or_init(|| {
            let bytes = fs::read(root.join(INDEX)).ok()?;
            serde_json::from_slice(&bytes).ok()
        })
        .as_ref()?;
    let base = Path::new("vat").join(key);
    lookup(index, key, |layer| {
        let item = crate::checkout_png::metadata(root, &base.join(layer))?;
        let dt = item.modified().ok()?.duration_since(UNIX_EPOCH).ok()?;
        Some([item.len(), dt.as_nanos().try_into().ok()?])
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn cache_requires_exactly_one_consistent_bake() {
        let mut receipt = serde_json::json!({
            "version":1, "generation":"0123456789abcdef0123456789abcdef",
            "units":{"v2_rider":[[4,101],[4,101],[4,101]]}
        });
        let ok = |_: &str| Some([4, 101]);
        assert!(lookup(&receipt, "v2_rider", ok).is_some());
        assert!(lookup(&receipt, "v2_other", ok).is_none());
        for layer in ["vat.json", "positions.png", "normals.png"] {
            assert!(
                lookup(&receipt, "v2_rider", |k| Some([
                    4,
                    if k == layer { 102 } else { 101 }
                ]))
                .is_none()
            );
            assert!(lookup(&receipt, "v2_rider", |k| (k != layer).then_some([4, 101])).is_none());
        }
        receipt["generation"] = "../vat".into();
        assert!(lookup(&receipt, "v2_rider", ok).is_none());
    }
}
