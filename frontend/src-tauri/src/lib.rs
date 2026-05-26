use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use tauri::{Manager, RunEvent};

struct BackendProc(Mutex<Option<Child>>);

/// Locate the bundled sidecar binary next to the app executable.
/// In `tauri build`, `externalBin` copies `docscope-backend-<target-triple>` into
/// `Contents/MacOS/` on macOS (or alongside the .exe on Windows).
fn find_bundled_backend() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let dir = exe.parent()?;
    // PyInstaller copies as `docscope-backend-aarch64-apple-darwin` etc.
    // Probe both the triple-suffixed and the plain name.
    let candidates = [
        "docscope-backend-aarch64-apple-darwin",
        "docscope-backend-x86_64-apple-darwin",
        "docscope-backend-x86_64-unknown-linux-gnu",
        "docscope-backend-x86_64-pc-windows-msvc.exe",
        "docscope-backend.exe",
        "docscope-backend",
    ];
    for name in candidates {
        let p = dir.join(name);
        if p.exists() {
            return Some(p);
        }
    }
    None
}

/// Dev fallback: run the backend via the developer's venv Python.
fn dev_backend_command() -> Option<Command> {
    let project_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .and_then(|p| p.parent())
        .map(|p| p.to_path_buf())?;
    let python = project_root.join(".venv_mac").join("bin").join("python");
    if !python.exists() {
        return None;
    }
    let backend_dir = project_root.join("backend");
    let mut cmd = Command::new(python);
    cmd.arg("run.py").current_dir(&backend_dir);
    Some(cmd)
}

fn spawn_backend() -> std::io::Result<Child> {
    let mut cmd = if let Some(bin) = find_bundled_backend() {
        eprintln!("[docscope] launching bundled backend: {}", bin.display());
        let mut c = Command::new(&bin);
        // Disable uvicorn's reload watcher in packaged builds.
        c.env("DOCSCOPE_NO_RELOAD", "1");
        c
    } else if let Some(c) = dev_backend_command() {
        eprintln!("[docscope] launching dev backend via venv Python");
        c
    } else {
        return Err(std::io::Error::new(
            std::io::ErrorKind::NotFound,
            "no backend binary found (neither bundled sidecar nor dev venv)",
        ));
    };

    cmd.stdout(Stdio::inherit()).stderr(Stdio::inherit()).spawn()
}

#[tauri::command]
fn backend_port() -> u16 {
    8765
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let child = spawn_backend().ok();
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_dialog::init())
        .manage(BackendProc(Mutex::new(child)))
        .invoke_handler(tauri::generate_handler![backend_port])
        .build(tauri::generate_context!())
        .expect("error while building tauri application");

    app.run(|app, event| {
        if let RunEvent::ExitRequested { .. } | RunEvent::Exit = event {
            if let Some(state) = app.try_state::<BackendProc>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                        let _ = child.wait();
                    }
                }
            }
        }
    });
}
