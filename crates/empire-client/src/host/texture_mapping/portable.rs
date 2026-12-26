//! Packed GLBs already reference the approved KTX2 pages. Only the universal distribution also
//! records original PNGs. Re-embed them on demand to retain glTF image labels, samplers and mips.
use super::{Cow, Glb, GltfError, LoadContext, Path, Value, json, png_chunks};
use std::io;

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid portable glTF fallback")
}

pub(super) async fn resolve(
    data: Vec<u8>,
    pages: &[Value],
    root: &Path,
    bc: bool,
    context: &mut LoadContext<'_>,
) -> Result<Vec<u8>, GltfError> {
    let mut missing = Vec::new();
    for page in pages {
        let file = page["ktx2"].as_str().ok_or_else(invalid)?;
        if !file.strip_prefix("textures/v2/").is_some_and(|name| {
            name.ends_with(".ktx2")
                && name
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
        }) {
            return Err(invalid().into());
        }
        if !bc || !root.join(file).is_file() {
            missing.push((page, file));
        }
    }
    if missing.is_empty() {
        return Ok(data);
    }
    let mut glb = Glb::from_slice(&data)?;
    let mut doc: Value = serde_json::from_slice(&glb.json).map_err(|_| invalid())?;
    let mut length = glb.bin.as_ref().ok_or(GltfError::MissingBlob)?.len();
    let mut images = Vec::with_capacity(missing.len());
    for (page, file) in missing {
        let digest = page["digest"].as_str().ok_or_else(invalid)?;
        let index = page["imageIndex"].as_u64().ok_or_else(invalid)? as usize;
        if digest.len() != 64
            || !digest.bytes().all(|c| c.is_ascii_hexdigit())
            || doc["images"][index]["uri"] != format!("../../{file}")
        {
            return Err(invalid().into());
        }
        let png = context
            .read_asset_bytes(format!("textures/fallback/{digest}.png"))
            .await?;
        if png_chunks(&png).ok_or_else(invalid)?
            != page["pngChunks"].as_str().ok_or_else(invalid)?
        {
            return Err(invalid().into());
        }
        let offset = length.next_multiple_of(4);
        length = offset.checked_add(png.len()).ok_or_else(invalid)?;
        let views = doc["bufferViews"].as_array_mut().ok_or_else(invalid)?;
        let view = views.len();
        views.push(json!({"buffer": 0, "byteOffset": offset, "byteLength": png.len()}));
        images.push(png);
        let image = doc["images"][index].as_object_mut().ok_or_else(invalid)?;
        image.remove("uri");
        image.insert("bufferView".into(), view.into());
        image.insert("mimeType".into(), "image/png".into());
    }
    let first = doc["buffers"]
        .get_mut(0)
        .and_then(Value::as_object_mut)
        .ok_or_else(invalid)?;
    first.insert("byteLength".into(), length.into());
    glb.json = Cow::Owned(serde_json::to_vec(&doc).map_err(|_| invalid())?);

    // Write the geometry exactly once. Appending each PNG to a cloned BIN and
    // then serializing that entire blob again doubled the fallback's peak copy.
    // Only the two little-endian GLB length fields depend on the extra bytes.
    let chunk = 20 + glb.json.len().next_multiple_of(4);
    let bin = u32::try_from(length.next_multiple_of(4)).map_err(|_| invalid())?;
    let total = u32::try_from(chunk + 8 + bin as usize).map_err(|_| invalid())?;
    let mut output = Vec::with_capacity(total as usize);
    glb.to_writer(&mut output)?;
    drop(data);
    for png in images {
        output.extend_from_slice(&png);
        output.resize(output.len().next_multiple_of(4), 0);
    }
    output[8..12].copy_from_slice(&total.to_le_bytes());
    output[chunk..chunk + 4].copy_from_slice(&bin.to_le_bytes());
    Ok(output)
}
