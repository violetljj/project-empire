//! Reload the source content pack without tying the window thread to Node or map generation.
use std::{
    borrow::Cow,
    env, fs, io,
    path::{Path, PathBuf},
    process::Command,
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

use bevy::prelude::*;
use empire_client_core::HostSettings;
use empire_host::{
    SimSpeed,
    skeleton_match::{self, SkeletonMatch},
};

use super::{REGISTRY, Session, publish};

const SOURCE: &str = "packages/data/src/packs/base/map-skeletons.ts";
const LOADER: &str = "tools/map-preview/skeletons.mjs";
const CHECK_INTERVAL: Duration = Duration::from_millis(400);

#[derive(Resource)]
pub(super) struct SkeletonWatch {
    root: PathBuf,
    parameters: SkeletonMatch,
    source: Vec<u8>,
    checked: Instant,
    worker: Option<JoinHandle<io::Result<Session>>>,
}

impl SkeletonWatch {
    pub(super) fn locate(parameters: SkeletonMatch) -> Option<Self> {
        // A desktop probe runs several levels below its checkout. A packaged debug install may have
        // no sources at all, in which case it uses the catalogue already linked into the executable.
        let cwd = env::current_dir().ok();
        let compiled_root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        cwd.as_deref()
            .into_iter()
            .flat_map(Path::ancestors)
            .chain(std::iter::once(compiled_root.as_path()))
            .find_map(|root| Self::in_checkout(root, parameters.clone()))
    }

    fn in_checkout(root: &Path, parameters: SkeletonMatch) -> Option<Self> {
        if !root.join(LOADER).is_file() {
            return None;
        }
        Some(Self {
            source: fs::read(root.join(SOURCE)).ok()?,
            root: root.to_owned(),
            parameters,
            checked: Instant::now(),
            worker: None,
        })
    }

    pub(super) fn catalog(&self) -> io::Result<Cow<'static, [u8]>> {
        if self.source.as_slice()
            == include_bytes!("../../../../packages/data/src/packs/base/map-skeletons.ts")
        {
            Ok(Cow::Borrowed(skeleton_match::PACKAGED_CATALOG))
        } else {
            read_catalog(&self.root).map(Cow::Owned)
        }
    }

    pub(super) fn generate(&self, settings: &HostSettings) -> io::Result<Session> {
        skeleton_match::spawn(
            REGISTRY,
            &self.catalog()?,
            &self.parameters,
            settings.speed,
            settings.paused,
        )
    }

    fn start_loading(&mut self, settings: &HostSettings) -> io::Result<()> {
        let (root, parameters) = (self.root.clone(), self.parameters.clone());
        let (speed, paused) = (settings.speed, settings.paused);
        self.worker = Some(
            thread::Builder::new()
                .name("empire-map-reload".into())
                .spawn(move || load(&root, &parameters, speed, paused))?,
        );
        Ok(())
    }
}

impl Drop for SkeletonWatch {
    fn drop(&mut self) {
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn load(
    root: &Path,
    parameters: &SkeletonMatch,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<Session> {
    skeleton_match::spawn(REGISTRY, &read_catalog(root)?, parameters, speed, paused)
}

fn read_catalog(root: &Path) -> io::Result<Vec<u8>> {
    let mut node = Command::new("node");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        node.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let output = node
        .current_dir(root)
        .arg("--experimental-strip-types")
        .arg(LOADER)
        .output()?;
    if !output.status.success() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            String::from_utf8_lossy(&output.stderr).into_owned(),
        ));
    }
    Ok(output.stdout)
}

pub(super) fn update(
    mut commands: Commands,
    watch: Option<ResMut<SkeletonWatch>>,
    settings: Res<HostSettings>,
) {
    let Some(mut watch) = watch else { return };
    let now = Instant::now();
    if watch
        .worker
        .as_ref()
        .is_some_and(|worker| !worker.is_finished())
    {
        return;
    }
    if watch.worker.is_none() && now.duration_since(watch.checked) < CHECK_INTERVAL {
        return;
    }
    watch.checked = now;
    let Ok(source) = fs::read(watch.root.join(SOURCE)) else {
        return;
    };
    let previous = watch.worker.take().map(|worker| {
        worker
            .join()
            .unwrap_or_else(|_| Err(io::Error::other("map reload worker panicked")))
    });
    if source != watch.source {
        // A second save overtook the worker: discard its result and build the latest source.
        watch.source = source;
        if let Err(error) = watch.start_loading(&settings) {
            error!("Unable to start map reload: {error}");
        }
    } else if let Some(result) = previous {
        match result {
            Ok(session) => {
                publish(&mut commands, session);
                commands.insert_resource(empire_input::Selection::default());
                commands.insert_resource(empire_input::BattlefieldInput::default());
                commands.insert_resource(empire_client_core::InputPresentation::default());
                info!(
                    "Map skeleton reloaded from {}",
                    watch.root.join(SOURCE).display()
                );
            }
            Err(error) => error!("Map skeleton reload failed; keeping the current match: {error}"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_client_core::{BattlefieldMap, HostRuntime};
    use std::sync::Arc;

    // The fixture runs the real exporter against editable TypeScript data in an isolated checkout.
    struct Checkout(PathBuf);

    impl Drop for Checkout {
        fn drop(&mut self) {
            for file in [SOURCE, LOADER] {
                let path = self.0.join(file);
                let _ = fs::remove_file(&path);
                let mut parent = path.parent();
                while let Some(directory) = parent {
                    let _ = fs::remove_dir(directory);
                    if directory == self.0 {
                        break;
                    }
                    parent = directory.parent();
                }
            }
        }
    }

    #[test]
    fn editing_a_copied_skeleton_restarts_the_same_seed_and_bad_edits_keep_the_live_host()
    -> io::Result<()> {
        let path = env::temp_dir().join(format!("empire-skeleton-edit-{}", std::process::id()));
        fs::create_dir(&path)?;
        let checkout = Checkout(path);
        let source = checkout.0.join(SOURCE);
        let loader = checkout.0.join(LOADER);
        fs::create_dir_all(source.parent().expect("source subtree"))?;
        fs::create_dir_all(loader.parent().expect("exporter subtree"))?;
        let original = format!(
            "export const BASE_MAP_SKELETONS: object[] = {};",
            std::str::from_utf8(skeleton_match::PACKAGED_CATALOG).expect("embedded JSON")
        );
        fs::write(&source, &original)?;
        fs::write(
            loader,
            include_bytes!("../../../../tools/map-preview/skeletons.mjs"),
        )?;

        let settings = HostSettings {
            paused: true,
            ..Default::default()
        };
        let watch = SkeletonWatch::in_checkout(&checkout.0, SkeletonMatch::default())
            .expect("live checkout");
        let (host, map) = watch.generate(&settings)?;
        let first = map.document.clone();
        let mut app = App::new();
        app.insert_resource(settings)
            .insert_resource(watch)
            .insert_resource(HostRuntime::from(host))
            .insert_resource(BattlefieldMap::from(map))
            .add_systems(PreUpdate, update);

        let settle = |app: &mut App| {
            app.world_mut().resource_mut::<SkeletonWatch>().checked =
                Instant::now() - CHECK_INTERVAL;
            app.update();
            let deadline = Instant::now() + Duration::from_secs(30);
            while app.world().resource::<SkeletonWatch>().worker.is_some() {
                assert!(Instant::now() < deadline, "skeleton reload timed out");
                thread::sleep(Duration::from_millis(5));
                app.update();
            }
        };
        fs::write(&source, "export const BASE_MAP_SKELETONS = ;")?;
        settle(&mut app);
        assert!(Arc::ptr_eq(
            &app.world().resource::<BattlefieldMap>().document,
            &first
        ));
        let label = first.name.rsplit_once(" #").expect("generated map title").0;
        let edited = original.replace(label, "Reload fixture");
        assert_ne!(edited, original);
        fs::write(&source, edited)?;
        settle(&mut app);
        let map = &app.world().resource::<BattlefieldMap>().document;
        assert!(!Arc::ptr_eq(map, &first));
        assert_eq!(map.seed, first.seed);
        assert_eq!(map.name, format!("Reload fixture #{}", first.seed));
        let view = app.world().resource::<HostRuntime>().sample_view().current;
        assert_eq!(view.tick, 0);
        assert!(Arc::ptr_eq(
            view.native_map.as_ref().expect("published opening"),
            map
        ));
        Ok(())
    }
}
