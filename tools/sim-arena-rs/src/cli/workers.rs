use std::thread;

pub(super) fn physical_cores() -> usize {
    let available = thread::available_parallelism().map_or(1, usize::from);
    os_cores()
        .filter(|n| *n > 0)
        .unwrap_or(available)
        .min(available)
}

#[cfg(target_os = "windows")]
fn os_cores() -> Option<usize> {
    use std::{os::windows::process::CommandExt, process::Command};
    let output = Command::new("powershell.exe")
        .args([
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum",
        ])
        .creation_flags(0x08000000) // CREATE_NO_WINDOW
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    std::str::from_utf8(&output.stdout)
        .ok()?
        .trim()
        .parse()
        .ok()
}

#[cfg(target_os = "linux")]
fn os_cores() -> Option<usize> {
    use std::{collections::BTreeSet, fs};
    let mut cores = BTreeSet::new();
    for entry in fs::read_dir("/sys/devices/system/cpu").ok()?.flatten() {
        let name = entry.file_name();
        if !name
            .to_str()
            .and_then(|s| s.strip_prefix("cpu"))
            .is_some_and(|id| id.parse::<usize>().is_ok())
        {
            continue;
        }
        let cpu = entry.path();
        if fs::read_to_string(cpu.join("online")).is_ok_and(|s| s.trim() == "0") {
            continue;
        }
        let topology = cpu.join("topology");
        let package = fs::read_to_string(topology.join("physical_package_id")).ok()?;
        let core = fs::read_to_string(topology.join("core_id")).ok()?;
        cores.insert((package, core));
    }
    Some(cores.len())
}

#[cfg(target_os = "macos")]
fn os_cores() -> Option<usize> {
    let out = std::process::Command::new("sysctl")
        .args(["-n", "hw.physicalcpu"])
        .output()
        .ok()?;
    std::str::from_utf8(&out.stdout).ok()?.trim().parse().ok()
}

#[cfg(not(any(target_os = "windows", target_os = "linux", target_os = "macos")))]
fn os_cores() -> Option<usize> {
    None
}
