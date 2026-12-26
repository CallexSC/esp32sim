//! Keep native persistence targets separate from each other and from other file arguments.
use super::{usage_error, Opts};
use std::path::{Path, PathBuf};

#[cfg(windows)]
fn identity(path: &Path) -> std::io::Result<(u64, u64)> {
    use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
    // Stable MetadataExt lacks volume_serial_number/file_index. BY_HANDLE_FILE_INFORMATION
    // consists of 13 DWORDs (each FILETIME is two), including volume and 64-bit index.
    #[link(name = "kernel32")]
    extern "system" { fn GetFileInformationByHandle(file: *mut std::ffi::c_void, info: *mut u32) -> i32; }
    let file = std::fs::OpenOptions::new().access_mode(0).open(path)?;
    let mut info = [0u32; 13];
    // SAFETY: the handle stays open and the aligned buffer covers the entire structure.
    if unsafe { GetFileInformationByHandle(file.as_raw_handle(), info.as_mut_ptr()) } == 0 {
        return Err(std::io::Error::last_os_error());
    }
    Ok((info[7] as u64, (info[11] as u64) << 32 | info[12] as u64))
}

#[cfg(unix)]
fn identity(path: &Path) -> std::io::Result<(u64, u64)> {
    use std::os::unix::fs::MetadataExt;
    path.metadata().map(|m| (m.dev(), m.ino()))
}

fn target(path: &Path) -> (PathBuf, Option<(u64, u64)>) {
    let fail = |e| -> ! { usage_error(&format!("cannot check {}: {e}", path.display())) };
    if cfg!(windows) && path.file_name().is_some_and(|s| s.to_string_lossy().contains(':')) {
        usage_error("persistence checks require ordinary files, not alternate streams");
    }
    match path.canonicalize() {
        Ok(p) => {
            #[cfg(any(unix, windows))]
            let id = Some(identity(&p).unwrap_or_else(|e| fail(e)));
            #[cfg(not(any(unix, windows)))]
            let id = None;
            (p, id)
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound && path.symlink_metadata().is_err() => {
            let dir = path.parent().filter(|d| !d.as_os_str().is_empty()).unwrap_or(Path::new("."));
            let name = path.file_name().unwrap_or_else(|| usage_error("missing persistence file name"));
            let mut name = name.to_string_lossy();
            if cfg!(windows) { name = name.trim_end_matches([' ', '.']).to_uppercase().into(); }
            (dir.canonicalize().unwrap_or_else(|e| fail(e)).join(name.as_ref()), None)
        }
        Err(e) => fail(e),
    }
}

pub(super) fn same_target(a: &str, b: impl AsRef<Path>) -> bool {
    let ((a, x), (b, y)) = (target(a.as_ref()), target(b.as_ref()));
    a == b || x.is_some() && x == y
}

fn outputs(o: &Opts) -> [Option<&str>; 3] {
    [o.rtc_file.as_deref(), o.flash_file.as_deref(), o.flash_out.as_deref()]
}

pub(super) fn check_input(o: &Opts, path: &Path) {
    for output in outputs(o).into_iter().flatten() {
        if same_target(output, path) {
            usage_error(&format!("persistence needs separate files: {output} and {}", path.display()));
        }
    }
}

pub(super) fn check_output(o: &Opts, path: &str) {
    check_input(o, Path::new(path));
    if let Some(image) = &o.flash_image {
        if same_target(image, path) { usage_error(&format!("use separate files for --flash-image and {path}")); }
    }
}

pub(super) fn check(o: &Opts) {
    for p in [&o.pcap, &o.wav, &o.tft_png, &o.gram_png, &o.vcd, &o.buslog, &o.regstat, &o.regtrace]
        .into_iter().flatten() { check_output(o, p); }
    if let Some(Some(p)) = &o.coverage { check_output(o, p); }
    if let Some((p, true)) = &o.sd { check_output(o, p); }
    let files = outputs(o);
    if files.iter().all(Option::is_none) { return; }
    for (i, path) in files.iter().enumerate() {
        if let Some(path) = path {
            let parent = Path::new(path).parent().filter(|d| !d.as_os_str().is_empty()).unwrap_or(Path::new("."));
            if !parent.is_dir() {
                let flag = ["--rtc-file", "--flash-file", "--flash-out"][i];
                usage_error(&format!("{flag}: missing directory {}", parent.display()));
            }
            target(path.as_ref());
            if files[..i].iter().flatten().any(|other| same_target(path, other)) {
                usage_error("use separate files for --rtc-file, --flash-file and --flash-out");
            }
        }
    }
    let check = |p: &str| check_input(o, Path::new(p));
    if let Some(p) = &o.rom { check_input(o, p); }
    for p in [&o.flash_image, &o.bootloader, &o.ptable, &o.app, &o.efuse_regs, &o.regs_init,
              &o.usb_host, &o.script, &o.cam_image].into_iter().flatten().chain(&o.elfs) { check(p); }
    if let Some((p, false)) = &o.sd { check(p); }
    if let Some(p) = o.cam_stream.as_deref().filter(|p| *p != "-") { check(p); }
    for spec in &o.flash_at { if let Some((_, p)) = spec.split_once('=') { check(p); } }
    for spec in &o.mic_wav { check(spec.strip_prefix("0:").or_else(|| spec.strip_prefix("1:")).unwrap_or(spec)); }
}
