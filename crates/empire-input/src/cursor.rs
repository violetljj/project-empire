use std::{
    collections::BTreeMap,
    fs, io,
    path::{Component as PathComponent, Path, PathBuf},
    time::{Duration, Instant},
};

use bevy::{
    asset::io::file::FileAssetReader,
    ecs::system::SystemParam,
    prelude::*,
    window::{CursorIcon, CustomCursor, CustomCursorImage, PrimaryWindow, SystemCursorIcon},
};
use serde_json::Value;

use super::{BattlefieldCursor as C, BattlefieldFocus, BattlefieldInput};

const FOLDER: &str = "ui/cursors";

fn cursor_style(cursor: C) -> (&'static str, SystemCursorIcon) {
    use SystemCursorIcon::{Crosshair, Default, Grabbing, NotAllowed, Pointer};
    match cursor {
        C::Default => ("default", Default),
        C::Pan => ("pan", Grabbing),
        C::Attack => ("attack", Crosshair),
        C::CounterAttack => ("counter_attack", Crosshair),
        C::Rally => ("rally", Crosshair),
        C::Flare => ("flare", Crosshair),
        C::Invalid => ("invalid", NotAllowed),
        C::Chop => ("chop", Pointer),
        C::Mine => ("mine", Pointer),
        C::Gather => ("gather", Pointer),
        C::Fish => ("fish", Pointer),
        C::Build => ("build", Pointer),
        C::Repair => ("repair", Pointer),
        C::Garrison => ("garrison", Pointer),
        C::Escort => ("escort", Pointer),
        C::Trade => ("trade", Pointer),
        C::Heal => ("heal", Pointer),
        C::Convert => ("convert", Pointer),
        C::Land => ("land", Pointer),
        C::Move => ("move", Pointer),
        C::Deposit => ("deposit", Pointer),
    }
}

#[derive(Default)]
struct CursorFile {
    path: PathBuf,
    handle: Option<Handle<Image>>,
    next_check: Option<Instant>,
}

impl CursorFile {
    fn image(&mut self, root: &Path, server: &AssetServer) -> Option<&Handle<Image>> {
        // Bevy keeps strong handles alive even after a file is deleted. Recheck only the
        // currently requested icon, at most once per second, without loading missing paths.
        let now = Instant::now();
        if self.next_check.is_none_or(|next| now >= next) {
            self.next_check = Some(now + Duration::from_secs(1));
            let file = root.join(&self.path);
            match file.try_exists() {
                Ok(true) => {
                    self.handle
                        .get_or_insert_with(|| server.load(self.path.clone()));
                }
                Ok(false) => self.handle = None,
                Err(error) => {
                    warn!("{}: {error}; using system cursor", file.display());
                    self.handle = None;
                }
            }
        }
        self.handle.as_ref()
    }
}

struct Entry {
    file32: CursorFile,
    file48: CursorFile,
    hotspot: [u16; 2],
}

impl Entry {
    fn parse(value: &Value) -> Result<Self, &'static str> {
        let file = |key| {
            let path = Path::new(
                value
                    .get(key)
                    .and_then(Value::as_str)
                    .ok_or("expected a PNG filename")?,
            );
            if !path.components().all(|component| {
                matches!(component, PathComponent::Normal(_) | PathComponent::CurDir)
            }) || path
                .extension()
                .is_none_or(|ext| !ext.eq_ignore_ascii_case("png"))
            {
                return Err("expected a PNG filename relative to ui/cursors");
            }
            Ok(CursorFile {
                path: Path::new(FOLDER).join(path),
                ..Default::default()
            })
        };
        let hotspot: [u16; 2] = serde_json::from_value(value["hotspot"].clone())
            .map_err(|_| "expected hotspot: [x, y]")?;
        if hotspot.iter().any(|&value| value >= 32) {
            return Err("hotspot is outside the 32px cursor");
        }
        Ok(Self {
            file32: file("file32")?,
            file48: file("file48")?,
            hotspot,
        })
    }

    /// Hotspots in the manifest use 32px coordinates. Choose the nearest physical size.
    fn variant(&mut self, scale: f32) -> (&mut CursorFile, u32, (u16, u16)) {
        let [x, y] = self.hotspot;
        if scale >= 1.25 {
            (
                &mut self.file48,
                48,
                ((x * 3).div_ceil(2), (y * 3).div_ceil(2)),
            )
        } else {
            (&mut self.file32, 32, (x, y))
        }
    }
}

#[derive(Resource)]
struct Theme {
    entries: BTreeMap<String, Entry>,
    root: PathBuf,
}

pub(super) fn load(mut commands: Commands, server: Option<Res<AssetServer>>) {
    if server.is_none() {
        return;
    }
    let root = FileAssetReader::get_base_path().join("assets");
    let path = root.join(FOLDER).join("cursors.json");
    let bytes = match fs::read(&path) {
        Ok(bytes) => bytes,
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            debug!("{} absent; using system cursors", path.display());
            return;
        }
        Err(error) => {
            warn!("{}: {error}; using system cursors", path.display());
            return;
        }
    };
    let manifest = match serde_json::from_slice::<BTreeMap<String, Value>>(&bytes) {
        Ok(manifest) => manifest,
        Err(error) => {
            warn!("{}: {error}; using system cursors", path.display());
            return;
        }
    };
    let mut entries = BTreeMap::new();
    for (name, value) in manifest {
        match Entry::parse(&value) {
            Ok(entry) => {
                entries.insert(name, entry);
            }
            Err(error) => warn!("{}: {name}: {error}; using system cursor", path.display()),
        }
    }
    commands.insert_resource(Theme { entries, root });
}

#[derive(SystemParam)]
pub(super) struct CursorAssets<'w> {
    theme: Option<ResMut<'w, Theme>>,
    server: Option<Res<'w, AssetServer>>,
    images: Option<Res<'w, Assets<Image>>>,
}

impl CursorAssets<'_> {
    fn custom(&mut self, name: &str, scale: f32) -> Option<CustomCursor> {
        let theme = self.theme.as_deref_mut()?;
        let (file, size, hotspot) = theme.entries.get_mut(name)?.variant(scale);
        let handle = file.image(&theme.root, self.server.as_deref()?)?;
        let image = self.images.as_ref()?.get(handle)?;
        (image.size() == UVec2::splat(size)).then_some(CustomCursor::Image(CustomCursorImage {
            handle: handle.clone(),
            hotspot,
            ..default()
        }))
    }
}

pub(super) fn apply(
    mut commands: Commands,
    windows: Query<(Entity, &Window, Option<&CursorIcon>), With<PrimaryWindow>>,
    input: Res<BattlefieldInput>,
    focus: Res<BattlefieldFocus>,
    mut assets: CursorAssets,
    mut web_owned: Local<bool>,
) {
    // WebView owns the pointer over its surface. Reapply even the same icon on returning.
    if focus.pointer {
        *web_owned = true;
        return;
    }
    let Ok((entity, window, current)) = windows.single() else {
        return;
    };
    let (name, fallback) = cursor_style(input.cursor);
    let icon = assets
        .custom(name, window.scale_factor())
        .map_or_else(|| CursorIcon::from(fallback), CursorIcon::from);
    if std::mem::take(&mut *web_owned) || current != Some(&icon) {
        debug!("battlefield cursor {name}: {icon:?}");
        commands.entity(entity).insert(icon);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dpi_selects_the_image_and_scales_its_hotspot() {
        let mut entry = Entry::parse(&serde_json::json!({
            "file32": "32/chop.png", "file48": "48/chop.png", "hotspot": [3, 8]
        }))
        .unwrap();
        let (file, size, hotspot) = entry.variant(1.);
        assert_eq!(
            (file.path.as_path(), size, hotspot),
            (Path::new("ui/cursors/32/chop.png"), 32, (3, 8))
        );
        let (file, size, hotspot) = entry.variant(1.5);
        assert_eq!(
            (file.path.as_path(), size, hotspot),
            (Path::new("ui/cursors/48/chop.png"), 48, (5, 12))
        );
        assert_eq!(cursor_style(C::Chop), ("chop", SystemCursorIcon::Pointer));
    }

    #[test]
    fn absent_png_replaces_a_previous_custom_cursor_without_a_new_hover() {
        let mut app = App::new();
        let mut entry = Entry::parse(&serde_json::json!({
            "file32":"absent32.png","file48":"absent48.png","hotspot":[4,4]
        }))
        .unwrap();
        entry.file32.handle = Some(Handle::default());
        app.add_plugins((
            MinimalPlugins,
            AssetPlugin {
                watch_for_changes_override: Some(false),
                ..default()
            },
        ))
        .insert_resource(Theme {
            entries: BTreeMap::from([("chop".into(), entry)]),
            root: std::env::temp_dir().join("empire-missing-cursor-fixture"),
        })
        .init_resource::<BattlefieldFocus>()
        .init_resource::<BattlefieldInput>()
        .add_systems(Update, apply);
        app.world_mut().resource_mut::<BattlefieldInput>().cursor = C::Chop;
        let window = app
            .world_mut()
            .spawn((
                PrimaryWindow,
                Window::default(),
                CursorIcon::Custom(CustomCursor::Image(CustomCursorImage::default())),
            ))
            .id();
        app.update();
        assert_eq!(
            app.world().get::<CursorIcon>(window),
            Some(&CursorIcon::from(SystemCursorIcon::Pointer))
        );
        assert!(
            app.world().resource::<Theme>().entries["chop"]
                .file32
                .handle
                .is_none()
        );
    }
}
