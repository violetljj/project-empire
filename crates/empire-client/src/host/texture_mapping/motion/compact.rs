//! The gameplay-only view of a packed motion pair. The PNG-compatible, full
//! images remain independently loadable for the inspector and procedural rigs.
use super::{
    AssetLoader, Atlas, ImageLoaderSettings, LoadContext, Pending, Reader, TypePath, header,
    invalid, io,
};
use empire_render::vat::{PackedBake, PackedLayout, bake_texture_settings};

#[derive(TypePath)]
pub struct PackedBakeLoader;

impl AssetLoader for PackedBakeLoader {
    type Asset = PackedBake;
    type Settings = ();
    type Error = io::Error;

    async fn load(
        &self,
        reader: &mut dyn Reader,
        _: &(),
        context: &mut LoadContext<'_>,
    ) -> io::Result<PackedBake> {
        // Registered by type only: don't intercept other JSON resources.
        let path = context.path().path();
        if !path.ends_with("vat.json") {
            return Err(invalid());
        }
        let folder = path.parent().ok_or_else(invalid)?.to_owned();
        let mut meta = Vec::new();
        reader.read_to_end(&mut meta).await?;
        let count = serde_json::from_slice::<serde_json::Value>(&meta)?["vertices"]
            .as_u64()
            .and_then(|v| usize::try_from(v).ok())
            .ok_or_else(invalid)?;
        let first = context
            .read_asset_bytes(folder.join("positions.evat"))
            .await
            .map_err(io::Error::other)?;
        let second = context
            .read_asset_bytes(folder.join("normals.evat"))
            .await
            .map_err(io::Error::other)?;
        let mut position = header(&first)?;
        let mut normal = header(&second)?;
        // Shared pages are addressed from the same asset tree as the pair.
        // A checkout mirror must never mix its tracks with a live rebake.
        if let Some(root) = folder.parent().and_then(|p| p.parent())
            && !root.as_os_str().is_empty()
        {
            for page in position.pages.iter_mut().chain(&mut normal.pages) {
                page.path = root
                    .join(&page.path)
                    .to_str()
                    .ok_or_else(invalid)?
                    .replace('\\', "/");
            }
        }
        let layout = pair(&mut position, &mut normal, count)?;

        let (mut positions, pages) = position.decode(None)?;
        drop(first);
        positions.read_pages(context, pages, None).await?;
        let (mut normals, pages) = normal.decode(Some(&mut positions.data))?;
        drop(second);
        normals
            .read_pages(context, pages, Some(&mut positions.data))
            .await?;

        let mut settings = ImageLoaderSettings::default();
        bake_texture_settings(&mut settings);
        Ok(PackedBake {
            positions: context.add_labeled_asset("positions", positions.image(&settings)),
            normals: context.add_labeled_asset("normals", normals.image(&settings)),
            layout,
        })
    }
}

fn pair(
    position: &mut Pending<'_>,
    normal: &mut Pending<'_>,
    count: usize,
) -> io::Result<PackedLayout> {
    let (p, n) = (&mut position.atlas, &mut normal.atlas);
    if p.channels != 3
        || n.channels != 2
        || p.width != n.width
        || p.height != n.height
        || p.frames != n.frames
    {
        return Err(invalid());
    }
    let (layout, columns) =
        PackedLayout::new(p.width, p.frames, count, &p.remap, &n.remap).ok_or_else(invalid)?;
    for atlas in [p, n] {
        select(atlas, &layout, &columns);
    }
    Ok(layout)
}

fn select(atlas: &mut Atlas, layout: &PackedLayout, columns: &[usize]) {
    // Preserve local and shared dictionary order. Only the scatter destinations
    // change. No source-size raster or temporary two-channel normal is needed.
    let mut remap = Vec::with_capacity(layout.width * (layout.height / atlas.frames));
    remap.extend(columns.iter().map(|&slot| atlas.remap[slot]));
    remap.resize(layout.width * (layout.height / atlas.frames), 0);
    atlas.width = layout.width;
    atlas.height = layout.height;
    atlas.remap = remap;
}
