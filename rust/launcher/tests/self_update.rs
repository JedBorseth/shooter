//! Runs the real launcher through an update of itself. On Windows the old
//! launcher waits for the new one, which must still be able to install the
//! game. macOS is left out: the changed copy would need signing again.
#![cfg(any(windows, target_os = "linux"))]

use std::fs::{self, File};
use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

use sha2::{Digest, Sha256};

const PLATFORM: &str = if cfg!(windows) {
    "windows-x86_64"
} else {
    "linux-x86_64"
};

fn asset(dir: &Path, file: &str) -> serde_json::Value {
    let bytes = fs::read(dir.join(file)).unwrap();
    let sha256: String = Sha256::digest(&bytes)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    serde_json::json!({ "file": file, "size": bytes.len(), "sha256": sha256 })
}

#[test]
fn an_updated_launcher_goes_on_to_install_the_game() {
    let host = tempfile::tempdir().unwrap();
    let home = tempfile::tempdir().unwrap();
    let old = fs::read(env!("CARGO_BIN_EXE_shooter-launcher")).unwrap();
    let launcher = home.path().join("launcher.exe");
    fs::copy(env!("CARGO_BIN_EXE_shooter-launcher"), &launcher).unwrap();

    // Bytes after the end of an executable change its hash and nothing else.
    let new = [old.as_slice(), b"new"].concat();
    fs::write(host.path().join("new-launcher.exe"), &new).unwrap();

    // Any program will do as the game; the launcher itself is at hand.
    let mut zip = zip::ZipWriter::new(File::create(host.path().join("game.zip")).unwrap());
    zip.start_file("game.exe", zip::write::SimpleFileOptions::default())
        .unwrap();
    zip.write_all(&old).unwrap();
    zip.finish().unwrap();

    let mut build = asset(host.path(), "game.zip");
    build["exe"] = "game.exe".into();
    let manifest = host.path().join("latest.json");
    let contents = serde_json::json!({
        "schema": 1,
        "build": "abc1234",
        "commit": "abc1234",
        "protocol": 1,
        "published": "2026-12-22T00:00:00Z",
        "builds": { PLATFORM: build },
        "launchers": { PLATFORM: asset(host.path(), "new-launcher.exe") },
    });
    fs::write(&manifest, contents.to_string()).unwrap();

    let output = Command::new(&launcher)
        .arg("--manifest")
        .arg(&manifest)
        .arg("--dir")
        .arg(home.path().join("games"))
        .args(["--crash-url", ""])
        .env("SHOOTER_LAUNCHER_DEBUG_SELF_UPDATE", "1")
        .env_remove("SHOOTER_LAUNCHER_NO_SELF_UPDATE")
        .env_remove("SHOOTER_LAUNCHER_RESTARTED")
        .stdin(Stdio::null())
        .output()
        .unwrap();
    let text = format!(
        "{}{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(text.contains("Updating the launcher..."), "{text}");
    assert!(!text.contains("already updating"), "{text}");
    assert!(text.contains("Starting build abc1234."), "{text}");
    assert!(
        fs::read(&launcher).unwrap() == new,
        "the launcher is replaced"
    );
}
