//! Native PCF85063 persistence with a one-instruction S3 app and no ROM dependency.
#[path = "../../tests/common.rs"]
mod common;
use std::{fs, path::{Path, PathBuf}, process::Command};

fn fixture() -> PathBuf {
    let dir = common::tmp("clock");
    fs::create_dir_all(&dir).unwrap();
    let mut image = vec![0xe9, 1, 0, 0];
    let entry = 0x4038_0000u32.to_le_bytes();
    image.extend(entry);
    image.resize(24, 0);
    image.extend(entry);
    image.extend([4, 0, 0, 0, 0x06, 0xff, 0xff, 0]); // Xtensa j .
    fs::write(dir.join("spin.bin"), image).unwrap();
    dir
}

fn command(dir: &Path) -> Command {
    let mut c = Command::new(env!("CARGO_BIN_EXE_esp32sim"));
    c.current_dir(dir).args(["--board", "waveshare-touch-lcd-3.49", "--boot", "app", "--app", "spin.bin",
        "--no-dump", "--max-insns", "65536"]);
    c
}

fn run(dir: &Path, args: &[&str], code: i32) -> String {
    let out = command(dir).args(args).output().unwrap();
    let log = String::from_utf8_lossy(&out.stderr);
    assert_eq!(out.status.code(), Some(code), "{args:?}: {log}");
    log.into_owned()
}

#[test]
fn rtc_alone_resumes_the_divider_and_saves_on_graceful_stops() {
    let d = fixture();
    let path = d.join("clock");
    run(&d, &["--rtc-file", "clock"], 0);
    let first = fs::read(&path).unwrap();
    assert_eq!(first.len(), 42);
    assert_eq!(&first[..8], b"PCF85063");
    let left = |b: &[u8]| u64::from_le_bytes(b[16..24].try_into().unwrap());
    run(&d, &["--rtc-file", "clock"], 0);
    let second = fs::read(&path).unwrap();
    assert!(left(&second) < left(&first));
    // Each process runs the same instruction budget. Compare actual phase deltas,
    // since translated blocks may overshoot a requested instruction count.
    assert_eq!(240_000_000 - left(&first), left(&first) - left(&second));
    run(&d, &["--rtc-file", "other", "--exit-on", "never"], 1);
    assert_eq!(fs::read(d.join("other")).unwrap().len(), 42);
    run(&d, &["--rtc-file", "timed", "--timeout", "1ms", "--max-insns", "1000000000"], 124);
    assert_eq!(fs::read(d.join("timed")).unwrap().len(), 42);
}

#[test]
fn malformed_and_conflicting_clocks_are_preserved() {
    let d = fixture();
    for size in [0, 41, 42, 43] {
        let bytes = vec![7; size];
        fs::write(d.join("clock"), &bytes).unwrap();
        assert!(run(&d, &["--rtc-file", "clock"], 2).contains("PCF85063"));
        assert_eq!(fs::read(d.join("clock")).unwrap(), bytes);
    }
    assert!(run(&d, &["--rtc-file", "clock", "--rtc-epoch", "1700000000"], 2).contains("mutually exclusive"));
    assert_eq!(fs::read(d.join("clock")).unwrap(), [7; 43]);
}

#[test]
fn persistence_conflicts_precede_any_output() {
    let d = fixture();
    fs::create_dir_all(d.join("sub")).unwrap();
    let file = d.join("original");
    fs::write(&file, b"preserve").unwrap();
    fs::hard_link(&file, d.join("alias")).unwrap();
    for (flag, other, path) in [
        ("--rtc-file", "--flash-image", "alias"), ("--rtc-file", "--flash-file", "sub/../original"),
        ("--rtc-file", "--flash-out", file.to_str().unwrap()), ("--rtc-file", "--tft-png", "./original"),
        ("--rtc-file", "--regtrace", "alias"), ("--flash-out", "--flash-image", "alias"),
        ("--flash-image", "--regtrace", "alias"),
        ("--flash-file", "--flash-out", "alias"), ("--flash-file", "--wav", "alias"),
    ] {
        assert!(run(&d, &[flag, "original", other, path, "--buslog", "unused"], 2).contains("separate"));
        assert_eq!(fs::read(&file).unwrap(), b"preserve");
        assert_eq!(fs::read(d.join("alias")).unwrap(), b"preserve");
        assert!(!d.join("unused").exists());
    }
    assert!(run(&d, &["--rtc-file", "new", "--flash-out", "sub/../new"], 2).contains("separate"));
    assert!(!d.join("new").exists());
}

#[cfg(unix)]
#[test]
fn linked_input_is_untouched() {
    let d = fixture();
    std::os::unix::fs::symlink("spin.bin", d.join("link")).unwrap();
    let original = fs::read(d.join("spin.bin")).unwrap();
    assert!(run(&d, &["--rtc-file", "link"], 2).contains("separate"));
    assert_eq!(fs::read(d.join("link")).unwrap(), original);
    assert!(d.join("link").is_symlink());
}

#[cfg(unix)]
#[test]
fn handled_term_saves_rtc_without_flash() {
    let d = fixture();
    let mut child = command(&d).args(["--rtc-file", "clock", "--max-insns", "100000000000"]).spawn().unwrap();
    std::thread::sleep(std::time::Duration::from_millis(1200));
    assert!(Command::new("kill").args(["-TERM", &child.id().to_string()]).status().unwrap().success());
    assert_eq!(child.wait().unwrap().code(), Some(130));
    assert_eq!(fs::read(d.join("clock")).unwrap().len(), 42);
}
