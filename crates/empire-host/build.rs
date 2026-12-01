use std::{env, fs, io, path::PathBuf, process::Command};

fn main() -> io::Result<()> {
    let source = "../../packages/data/src/packs/base/map-skeletons.ts";
    let loader = "../../tools/map-preview/skeletons.mjs";
    println!("cargo:rerun-if-changed={source}");
    println!("cargo:rerun-if-changed=../../packages/contracts/src/skeleton.ts");
    println!("cargo:rerun-if-changed={loader}");
    let output = Command::new("node")
        .args(["--experimental-strip-types", loader])
        .output()?;
    if !output.status.success() {
        return Err(io::Error::other(format!(
            "exporting the base map skeletons: {}",
            String::from_utf8_lossy(&output.stderr)
        )));
    }
    let directory = env::var_os("OUT_DIR").expect("Cargo supplies its build output directory");
    fs::write(
        PathBuf::from(directory).join("map-skeletons.json"),
        output.stdout,
    )
}
