// Native Node also runs this exporter during a Rust-only desktop build or hot reload.
import { BASE_MAP_SKELETONS } from '../../packages/data/src/packs/base/map-skeletons.ts';

process.stdout.write(JSON.stringify(BASE_MAP_SKELETONS));
