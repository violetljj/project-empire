//! Exercise the actual CLI and its published files. Keep the original immutable.
use std::{fs, path::Path, process::Command};

#[test]
fn extending_a_sealed_schedule_matches_fresh_and_rejects_mixed_inputs() {
    let root = std::env::temp_dir().join(format!("empire-extend-{}", std::process::id()));
    fs::create_dir(&root).unwrap();
    struct Scratch<'a>(&'a Path);
    impl Drop for Scratch<'_> {
        fn drop(&mut self) {
            fs::remove_dir_all(self.0).expect("clean test output");
        }
    }
    let _scratch = Scratch(&root);
    let run = |dir: &str, args: &[&str], success: bool| {
        let result = Command::new(env!("CARGO_BIN_EXE_empire-sim-arena"))
            .current_dir(&root)
            .args(["--out", dir, "--workers", "1"])
            .args(args)
            .output()
            .unwrap();
        assert_eq!(
            result.status.success(),
            success,
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        result.stderr
    };
    let read = |dir: &str, name: &str| fs::read(root.join(dir).join(name)).unwrap();
    let grow = ["--extend-from", "start", "--matches", "2"];
    run(
        "start",
        &["--matches", "1", "--max-ticks", "5", "--compact"],
        true,
    );
    let log = "checkpoint.jsonl.gz";
    let original = read("start", log);
    run("more", &grow, true);
    let time: serde_json::Value = serde_json::from_slice(&read("more", "timing.json")).unwrap();
    assert_eq!(time["resumedGames"], 1);
    assert_eq!(time["completedThisRun"], 1);
    run(
        "fresh",
        &[
            "--matches",
            "2",
            "--max-ticks",
            "5",
            "--compact",
            "--profile",
        ],
        true,
    );
    for name in ["games.json.gz", "summary.json"] {
        assert_eq!(read("more", name), read("fresh", name));
    }
    assert!(root.join("fresh/phase-1.json").is_file());
    run(
        "changed",
        &["--extend-from", "start", "--matches", "2", "--seed", "19"],
        false,
    );
    fs::create_dir(root.join("old")).unwrap();
    fs::write(root.join("old/summary.json"), b"keep").unwrap();
    run("old", &grow, false);
    assert_eq!(read("old", "summary.json"), b"keep");
    run("start", &grow, false);
    assert_eq!(read("start", log), original);
    let mut bad = original;
    bad.pop();
    fs::write(root.join("start").join(log), &bad).unwrap();
    let error = run("torn", &grow, false);
    assert!(String::from_utf8_lossy(&error).contains("digest"));
    assert_eq!(read("start", log), bad);
}
