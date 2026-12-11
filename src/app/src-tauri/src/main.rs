// lipa desk: the desktop app. A small window and a tray icon around the voice engine (src/engine, built into the
// folder engine/ inside the app). The engine serves every screen on http://127.0.0.1:<port> (Settings, Talk, the lipa page) and does
// the listening and speaking; this shell starts it, shows it, and stops it when the app quits.
// The engine takes port 8045, or the next free one up to 8048, and says which (LIPA_ENGINE_PORT=...): the window follows it.
// YouTube plays in the app's own player window: the engine asks for it (LIPA_PLAYER {"open": url} / {"do": "pause"}), and is told
// when that window closes ("player-closed" on its stdin).
// Pairing with a lipa page asks you first: the engine asks (LIPA_PAIR {"id", "name", "page"}), this app shows its own Allow /
// Deny window and answers on the engine's stdin (pair-allow 1 / pair-deny 1), which no other program can write to.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::sync::Mutex;
use std::time::Duration;

use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{AppHandle, Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_autostart::{MacosLauncher, ManagerExt};
use tauri_plugin_shell::ShellExt;
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind};

const PORTS: std::ops::RangeInclusive<u16> = 8045..=8048;

#[derive(Default)]
struct Engine {
    child: Mutex<Option<CommandChild>>,
    port: Mutex<Option<u16>>,
    start: Mutex<String>, // When it starts by itself: "tray" (at login, in the menu bar), "window" (at login, shown) or "manual"
    listening: Mutex<bool>, // The microphone is on, waiting for its name (Settings › Microphone: always on)
    listen_item: Mutex<Option<MenuItem<tauri::Wry>>>, // The menu bar's "Stop listening" / "Listen for its name"
}

fn addr(port: u16) -> SocketAddr {
    SocketAddr::from(([127, 0, 0, 1], port))
}

// An engine already running on this port (started by hand while developing): its settings page answers
fn is_engine(port: u16) -> bool {
    let Ok(mut s) = TcpStream::connect_timeout(&addr(port), Duration::from_millis(300)) else { return false };
    let _ = s.set_read_timeout(Some(Duration::from_millis(800)));
    let _ = s.write_all(b"GET /lipa-speech/settings HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n");
    let mut head = [0u8; 12];
    s.read_exact(&mut head).is_ok() && head.ends_with(b"200")
}

fn open_port(app: &AppHandle, port: u16) {
    app.state::<Engine>().port.lock().unwrap().replace(port);
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        // The engine says its port just before it starts listening: wait until it does
        for _ in 0..100 {
            if TcpStream::connect_timeout(&addr(port), Duration::from_millis(200)).is_ok() {
                break;
            }
            tokio_sleep(100).await;
        }
        if opened_at_login() && *app.state::<Engine>().start.lock().unwrap() != "window" {
            go_home(&app);  // Ready behind the tray icon; the window shows when the person opens it
        } else {
            show(&app, true);
        }
    });
}

async fn tokio_sleep(ms: u64) {
    tauri::async_runtime::spawn_blocking(move || std::thread::sleep(Duration::from_millis(ms))).await.ok();
}

// Words for the person on the starting screen (splash/index.html)
fn tell(app: &AppHandle, text: &str) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.eval(&format!("window.lipaProblem && window.lipaProblem({:?})", text));
    }
}

fn go_home(app: &AppHandle) {
    let Some(w) = app.get_webview_window("main") else { return };
    if let Some(port) = *app.state::<Engine>().port.lock().unwrap() {
        // ?app: this is the app's own window, the one that keeps the microphone on (not the page open in a browser)
        let _ = w.navigate(Url::parse(&format!("http://127.0.0.1:{port}/?app")).unwrap());
    }
}

fn show(app: &AppHandle, home: bool) {
    let Some(w) = app.get_webview_window("main") else { return };
    if home {
        go_home(app);
    }
    let _ = w.show();
    let _ = w.unminimize();
    let _ = w.set_focus();
}

// "Pair lipa desk with ...?": the engine waits for your answer (a minute; no answer is no)
fn ask_pair(app: &AppHandle, order: &str) {
    let Ok(asked) = serde_json::from_str::<serde_json::Value>(order) else { return };
    let Some(id) = asked["id"].as_u64() else { return };
    let page = asked["page"].as_str().unwrap_or_default();
    let name = asked["name"].as_str().unwrap_or_default();
    let who = if name.is_empty() { page.to_string() } else { format!("{name} ({page})") };
    show(app, false);
    let mut dialog = app.dialog()
        .message(format!("Pair lipa desk with {who}?\n\nWhat you say goes to this page's chat while it is connected. \
            Allow it only if you just pressed Connect on your lipa dashboard."))
        .title("Pair lipa desk?")
        .kind(MessageDialogKind::Warning)
        .buttons(MessageDialogButtons::OkCancelCustom("Allow".into(), "Deny".into()));
    if let Some(w) = app.get_webview_window("main") {
        dialog = dialog.parent(&w);
    }
    let app = app.clone();
    dialog.show(move |allowed| {
        let line = format!("{} {id}\n", if allowed { "pair-allow" } else { "pair-deny" });
        if let Some(child) = app.state::<Engine>().child.lock().unwrap().as_mut() {
            let _ = child.write(line.as_bytes());
        }
    });
}

// Started by the computer at login (the autostart entry passes this): stay in the tray until the person opens it
const AT_LOGIN: &str = "--at-login";

fn opened_at_login() -> bool {
    std::env::args().any(|a| a == AT_LOGIN)
}

// The engine says what Settings has (Start: at login in the menu bar, at login with the window, or only when opened):
// make the login entry match. Starting at login, the window shows only for "window".
// Only in installed apps: a development build would register itself, from its build folder.
fn start_at_login(app: &AppHandle, on: bool) {
    if cfg!(debug_assertions) {
        eprintln!("start at login: {on} (not changed by a development build)");
        return;
    }
    let launch = app.autolaunch();
    if launch.is_enabled().unwrap_or(!on) != on {
        let done = if on { launch.enable() } else { launch.disable() };
        if let Err(e) = done {
            eprintln!("start at login: {e}");
        }
    }
}

// The engine says the microphone is on, waiting for its name, or off again: the menu bar shows it (a dot by the icon) and
// offers to stop it, or start it again
fn listening(app: &AppHandle, on: bool) {
    *app.state::<Engine>().listening.lock().unwrap() = on;
    if let Some(item) = app.state::<Engine>().listen_item.lock().unwrap().as_ref() {
        let _ = item.set_text(if on { "Stop listening" } else { "Start listening" });
    }
    if let Some(tray) = app.tray_by_id("main") {
        let _ = tray.set_title(if on { Some("●") } else { None::<&str> });
        let _ = tray.set_tooltip(Some(if on { "lipa desk: listening for its name" } else { "lipa desk" }));
    }
}

fn toggle_listening(app: &AppHandle) {
    let on = *app.state::<Engine>().listening.lock().unwrap();
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.eval(if on { "window.lipaStopListening && window.lipaStopListening()" } else { "window.lipaListen && window.lipaListen(true)" });
    }
}

// lipa's dashboard pressed "Talk now": the window comes to the front and the home screen starts a call. Run by the app, the
// call counts as the person's own tap, so the microphone and the voice may start without one.
fn talk_now(app: &AppHandle) {
    show(app, false);
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.eval("window.lipaTalk && window.lipaTalk()");
    }
}

// Runs in the player window on every page. It uses YouTube's own player (#movie_player: playVideo, getPlayerState, mute...),
// which keeps its state; changing the <video> element directly is undone by it.
// - ads play muted, and the sound comes back as it was when the video starts. YouTube marks its player "ad-showing"
//   during an ad. Nothing is skipped or blocked.
const PLAYER_SCRIPT: &str = r#"
(() => {
  let inAd = false, wasMuted = false, page = '';
  window.__lipaPaused = false;
  setInterval(() => {
    const yt = document.getElementById('movie_player'), v = document.querySelector('video.html5-main-video') || document.querySelector('video');
    if (!yt || !v || typeof yt.getPlayerState !== 'function') return;
    const ad = yt.classList.contains('ad-showing'), state = yt.getPlayerState();
    if (ad && !inAd) { inAd = true; wasMuted = yt.isMuted(); yt.mute(); }
    else if (ad && !yt.isMuted()) yt.mute();
    else if (!ad && inAd) { inAd = false; if (!wasMuted) yt.unMute(); }
    if (location.href !== page) { page = location.href; window.__lipaPaused = false; }
    if (!ad && state === 1 && v.currentTime > 2) window.__lipaStarted = location.href;  // Playing: no more nudges (start_playing)
  }, 400);
})();
"#;

// The player window: YouTube pages only
fn player_open(app: &AppHandle, url: &str) {
    let Ok(url) = Url::parse(url) else { return };
    if url.scheme() != "https" || !matches!(url.host_str(), Some("www.youtube.com" | "youtube.com")) {
        return;
    }
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        if let Some(w) = handle.get_webview_window("player") {
            let _ = w.navigate(url);
            let _ = w.show();
            return;
        }
        #[allow(unused_mut)]
        let mut builder = WebviewWindowBuilder::new(&handle, "player", WebviewUrl::External(url))
            .title("YouTube · lipa desk")
            .inner_size(720.0, 460.0)
            .min_inner_size(360.0, 240.0)
            .initialization_script(PLAYER_SCRIPT);
        #[cfg(target_os = "macos")]
        if let Some(mtm) = objc2::MainThreadMarker::new() {
            use objc2_web_kit::{WKAudiovisualMediaTypes, WKWebViewConfiguration};
            let config = unsafe { WKWebViewConfiguration::new(mtm) };
            unsafe { config.setMediaTypesRequiringUserActionForPlayback(WKAudiovisualMediaTypes::None) };
            builder = builder.with_webview_configuration(config);
        }
        if let Err(e) = builder.build() {
            eprintln!("player window: {e}");
        }
    });
}

// A new video can load paused ("unstarted"): YouTube only starts it for a person's tap, and WebKit counts JavaScript run by
// the app (eval) as one, but not the page script above. So for its first 25 seconds, until it plays, the app starts it,
// unless a pause was asked for. An ad first is fine: it keeps nudging until the video itself plays.
const START_PLAYING: &str = "{ const yt = document.getElementById('movie_player'); \
  if (yt && typeof yt.getPlayerState === 'function' && !window.__lipaPaused && window.__lipaStarted !== location.href \
      && [-1, 2, 5].includes(yt.getPlayerState())) yt.playVideo(); }";

fn start_playing(app: &AppHandle) {
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        for _ in 0..25 {
            tokio_sleep(1000).await;
            let Some(w) = app.get_webview_window("player") else { return };
            let _ = w.eval(START_PLAYING);
        }
    });
}

// What each control does on the YouTube page
fn player_do(app: &AppHandle, name: &str) {
    if name == "close" {  // Closing it stops the music; the engine hears "player-closed" as for the window's own close button
        if let Some(w) = app.get_webview_window("player") {
            let _ = w.destroy();
        }
        return;
    }
    const YT: &str = "const yt = document.getElementById('movie_player'), v = document.querySelector('video'), api = yt && typeof yt.playVideo === 'function';";
    let js = match name {
        "pause" => "window.__lipaPaused = true; api ? yt.pauseVideo() : v && v.pause();",
        "resume" => "window.__lipaPaused = false; api ? yt.playVideo() : v && v.play();",
        "next" => "if (api) yt.nextVideo(); else { const b = document.querySelector('.ytp-next-button'); b && b.click(); }",
        "previous" => "history.back();",
        "replay" => "window.__lipaPaused = false; if (api) { yt.seekTo(0, true); yt.playVideo(); } else if (v) { v.currentTime = 0; v.play(); }",
        "mute" => "api ? yt.mute() : v && (v.muted = true);",
        "unmute" => "api ? yt.unMute() : v && (v.muted = false);",
        "louder" => "if (api) { yt.unMute(); yt.setVolume(Math.min(100, yt.getVolume() + 20)); } else if (v) { v.muted = false; v.volume = Math.min(1, v.volume + 0.2); }",
        "quieter" => "if (api) yt.setVolume(Math.max(5, yt.getVolume() - 20)); else if (v) v.volume = Math.max(0.05, v.volume - 0.2);",
        _ => return,
    };
    if let Some(w) = app.get_webview_window("player") {
        let _ = w.eval(&format!("{{ {YT} {js} }}"));
    }
}

fn player_order(app: &AppHandle, order: &str) {
    let Ok(order) = serde_json::from_str::<serde_json::Value>(order) else { return };
    if let Some(url) = order.get("open").and_then(|u| u.as_str()) {
        player_open(app, url);
        start_playing(app);
    } else if let Some(name) = order.get("do").and_then(|d| d.as_str()) {
        player_do(app, name);
        if matches!(name, "next" | "previous") {
            start_playing(app);
        }
    }
}

/// While developing: the engine straight from the source code, with the build's Python (.build-venv, made by
/// packaging/build_sidecar.py), so a change to the engine or an agent needs only an app restart, not a rebuild.
/// LIPA_PACKED=1 runs the packed engine instead (as the installer has it). Never in a release build.
#[cfg(debug_assertions)]
fn source_engine() -> Option<(std::path::PathBuf, String)> {
    if std::env::var_os("LIPA_PACKED").is_some() {
        return None;
    }
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let python = root.join(if cfg!(windows) { ".build-venv/Scripts/python.exe" } else { ".build-venv/bin/python" });
    if !python.exists() {
        return None;
    }
    let sep = if cfg!(windows) { ";" } else { ":" };
    let path = format!("{}{sep}{}", root.join("src/engine").display(), root.join("src").display());
    println!("engine: from source ({})", python.display());
    Some((python, path))
}

#[cfg(not(debug_assertions))]
fn source_engine() -> Option<(std::path::PathBuf, String)> {
    None
}

fn start_engine(app: &AppHandle) -> tauri::Result<()> {
    if let Some(port) = PORTS.into_iter().find(|p| is_engine(*p)) {
        open_port(app, port);
        return Ok(());
    }
    // LIPA_EXIT_WITH_STDIN: the engine stops by itself when this app goes away, even if it is killed
    // The engine is a folder inside the app (engine/: lipa-engine and its libraries), so it starts without unpacking
    let exe = if cfg!(windows) { "lipa-engine.exe" } else { "lipa-engine" };
    let command = match source_engine() {
        Some((python, path)) => app.shell().command(python)
            .args(["-c", "from lipa_speech.server import main; main()"])
            .env("PYTHONPATH", path),
        None => app.shell().command(app.path().resource_dir()?.join("engine").join(exe)),
    };
    let command = command.env("LIPA_EXIT_WITH_STDIN", "1");
    // While developing: the engine reads its page from source, so a UI change needs only a reload (no engine rebuild)
    #[cfg(debug_assertions)]
    let command = command.env("LIPA_UI_DIR", concat!(env!("CARGO_MANIFEST_DIR"), "/../../engine/lipa_speech/ui"));
    let (mut events, child) = command.spawn().map_err(|e| tauri::Error::Anyhow(e.into()))?;
    app.state::<Engine>().child.lock().unwrap().replace(child);
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let mut started = false;
        while let Some(event) = events.recv().await {
            match event {
                CommandEvent::Stdout(line) | CommandEvent::Stderr(line) => {
                    let line = String::from_utf8_lossy(&line);
                    print!("{line}");
                    if let Some(port) = line.trim().strip_prefix("LIPA_ENGINE_PORT=").and_then(|p| p.parse().ok()) {
                        started = true;
                        open_port(&app, port);
                    } else if let Some(order) = line.trim().strip_prefix("LIPA_PLAYER ") {
                        player_order(&app, order);
                    } else if let Some(start) = line.trim().strip_prefix("LIPA_AUTOSTART=") {
                        *app.state::<Engine>().start.lock().unwrap() = start.to_string();
                        start_at_login(&app, start != "manual");
                    } else if let Some(order) = line.trim().strip_prefix("LIPA_PAIR ") {
                        ask_pair(&app, order);
                    } else if let Some(on) = line.trim().strip_prefix("LIPA_LISTENING=") {
                        listening(&app, on == "on");
                    } else if line.trim() == "Ready." {  // Microphone always on: it starts listening now, as if you tapped
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.eval("window.lipaReady && window.lipaReady()");
                        }
                    } else if line.trim() == "LIPA_TALK" {
                        talk_now(&app);
                    } else if let Some(problem) = line.trim().strip_prefix("LIPA_ENGINE_ERROR=") {
                        tell(&app, problem);
                    }
                }
                CommandEvent::Terminated(_) if !started => tell(&app, "lipa desk stopped while starting. Open it again; if it keeps happening, restart the computer."),
                _ => {}
            }
        }
    });
    Ok(())
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_autostart::init(MacosLauncher::LaunchAgent, Some(vec![AT_LOGIN])))
        .manage(Engine::default())
        .setup(|app| {
            if !opened_at_login() {  // At login it starts quietly, in the tray; otherwise the window shows while the engine starts
                if let Some(w) = app.get_webview_window("main") {
                    let _ = w.show();
                }
            }
            start_engine(app.handle())?;
            let open = MenuItem::with_id(app, "open", "Open lipa desk", true, None::<&str>)?;
            let listen = MenuItem::with_id(app, "listen", "Start listening", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit lipa desk", true, None::<&str>)?;
            app.state::<Engine>().listen_item.lock().unwrap().replace(listen.clone());
            TrayIconBuilder::with_id("main")
                .icon(app.default_window_icon().unwrap().clone())
                .tooltip("lipa desk")
                .menu(&Menu::with_items(app, &[&open, &listen, &quit])?)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" => show(app, true),
                    "listen" => toggle_listening(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;
            Ok(())
        })
        // Closing the main window keeps lipa desk in the tray (the menu-bar icon); Quit there stops it.
        // Closing the player stops the music, and the engine is told
        .on_window_event(|window, event| match event {
            WindowEvent::CloseRequested { api, .. } if window.label() == "main" => {
                let _ = window.hide();
                api.prevent_close();
            }
            WindowEvent::Destroyed if window.label() == "player" => {
                eprintln!("player window closed");
                if let Some(child) = window.app_handle().state::<Engine>().child.lock().unwrap().as_mut() {
                    let _ = child.write(b"player-closed\n");
                }
            }
            _ => {}
        })
        .build(tauri::generate_context!())
        .expect("lipa desk couldn't start");

    app.run(|app, event| match event {
        RunEvent::Exit => {
            if let Some(child) = app.state::<Engine>().child.lock().unwrap().take() {
                let _ = child.kill();
            }
        }
        #[cfg(target_os = "macos")]
        RunEvent::Reopen { .. } => show(app, false),
        _ => {}
    });
}
