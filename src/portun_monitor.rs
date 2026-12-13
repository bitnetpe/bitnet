// Portun: monitoreo del equipo (Windows). Lo usa el latido de src/hbbs_http/sync.rs.
use hbb_common::{
    log,
    sysinfo::{Disks, System},
};
use serde_json::{json, Value};
use std::{
    collections::HashSet,
    sync::{
        atomic::{AtomicBool, Ordering},
        Mutex,
    },
    time::{Duration, Instant},
};

static SYS: Mutex<Option<System>> = Mutex::new(None);
static LAST_METRICS: Mutex<Option<Instant>> = Mutex::new(None);
static NEXT_INVENTORY: Mutex<Option<Instant>> = Mutex::new(None);
static LAST_INVENTORY: Mutex<Option<Instant>> = Mutex::new(None);
static SCANNING: AtomicBool = AtomicBool::new(false);

const METRICS_EVERY: Duration = Duration::from_secs(55);
const INVENTORY_EVERY: Duration = Duration::from_secs(12 * 3600);
const INVENTORY_FIRST: Duration = Duration::from_secs(10 * 60);
const INVENTORY_MIN_GAP: Duration = Duration::from_secs(10 * 60);
const UPDATES_TIMEOUT: Duration = Duration::from_secs(300);

fn round1(v: f64) -> f64 {
    (v * 10.).round() / 10.
}

fn cut(s: &str, max: usize) -> String {
    s.trim().chars().take(max).collect()
}

/// CPU, memoria, discos fijos, batería y tiempo encendido; None si aún no toca (una lectura por minuto).
pub fn metrics_if_due() -> Option<Value> {
    {
        let mut last = LAST_METRICS.lock().ok()?;
        if last.map_or(false, |t| t.elapsed() < METRICS_EVERY) {
            return None;
        }
        *last = Some(Instant::now());
    }
    let mut guard = SYS.lock().ok()?;
    let first = guard.is_none();
    let sys = guard.get_or_insert_with(System::new);
    sys.refresh_cpu();
    sys.refresh_memory();
    // la CPU se mide entre dos lecturas: la primera no tiene valor
    let cpu = if first { Value::Null } else { json!(round1(sys.global_cpu_info().cpu_usage() as f64)) };
    let total = sys.total_memory();
    let mem = if total > 0 { json!(round1(sys.used_memory() as f64 * 100. / total as f64)) } else { Value::Null };
    let up = sys.uptime();
    drop(guard);
    let mut seen = HashSet::new();
    let disks: Vec<Value> = Disks::new_with_refreshed_list()
        .list()
        .iter()
        .filter(|d| !d.is_removable() && d.total_space() > 0)
        .filter_map(|d| {
            let m = d.mount_point().to_string_lossy().trim_end_matches('\\').to_string();
            if m.is_empty() || !seen.insert(m.clone()) {
                return None;
            }
            Some(json!({ "m": cut(&m, 40), "total": d.total_space(), "free": d.available_space().min(d.total_space()) }))
        })
        .take(26)
        .collect();
    Some(json!({ "cpu": cpu, "mem": mem, "disks": disks, "bat": battery(), "up": up }))
}

fn battery() -> Value {
    use winapi::um::winbase::{GetSystemPowerStatus, SYSTEM_POWER_STATUS};
    let mut st: SYSTEM_POWER_STATUS = unsafe { std::mem::zeroed() };
    if unsafe { GetSystemPowerStatus(&mut st) } == 0 {
        return Value::Null;
    }
    // 128: sin batería; 255: desconocido
    if st.BatteryFlag & 128 != 0 || st.BatteryFlag == 255 || st.BatteryLifePercent > 100 {
        return Value::Null;
    }
    json!({ "pct": st.BatteryLifePercent, "ac": st.ACLineStatus == 1 })
}

/// ¿Toca enviar el inventario? A pedido de la consola (con 10 min de separación) o cada 12 h.
/// Si devuelve true, el inventario queda marcado «en curso» hasta llamar a `inventory_done`.
pub fn inventory_begin(requested: bool) -> bool {
    let now = Instant::now();
    let Ok(mut next) = NEXT_INVENTORY.lock() else { return false };
    let next_at = *next.get_or_insert(now + INVENTORY_FIRST);
    let recent = LAST_INVENTORY.lock().ok().and_then(|l| *l).map_or(false, |t| t.elapsed() < INVENTORY_MIN_GAP);
    let due = (requested && !recent) || now >= next_at;
    if !due {
        return false;
    }
    if SCANNING.compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst).is_err() {
        return false;
    }
    *next = Some(now + INVENTORY_EVERY);
    true
}

pub fn inventory_done() {
    if let Ok(mut l) = LAST_INVENTORY.lock() {
        *l = Some(Instant::now());
    }
    SCANNING.store(false, Ordering::SeqCst);
}

/// Software instalado y actualizaciones pendientes (bloqueante: puede tardar minutos por Windows Update).
pub fn collect_inventory() -> Value {
    let software = installed_software();
    let updates = pending_updates();
    json!({ "software": software, "updates": updates })
}

fn installed_software() -> Vec<Value> {
    use winreg::{enums::*, RegKey};
    const UNINSTALL: &str = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall";
    let mut roots: Vec<(RegKey, String)> = vec![
        (RegKey::predef(HKEY_LOCAL_MACHINE), UNINSTALL.to_owned()),
        (RegKey::predef(HKEY_LOCAL_MACHINE), "Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall".to_owned()),
    ];
    // programas instalados solo para un usuario (perfiles cargados)
    let users = RegKey::predef(HKEY_USERS);
    for sid in users.enum_keys().flatten() {
        if sid.starts_with("S-1-5-21-") && !sid.ends_with("_Classes") {
            roots.push((RegKey::predef(HKEY_USERS), format!("{sid}\\{UNINSTALL}")));
        }
    }
    let mut seen = HashSet::new();
    let mut out = Vec::new();
    for (hive, path) in roots {
        let Ok(root) = hive.open_subkey_with_flags(&path, KEY_READ) else { continue };
        for name in root.enum_keys().flatten() {
            let Ok(k) = root.open_subkey_with_flags(&name, KEY_READ) else { continue };
            let n: String = k.get_value("DisplayName").unwrap_or_default();
            if n.trim().is_empty() || k.get_value::<u32, _>("SystemComponent").unwrap_or(0) == 1 {
                continue;
            }
            if k.get_value::<String, _>("ParentKeyName").is_ok() {
                continue; // parches y componentes de otro programa
            }
            let release: String = k.get_value("ReleaseType").unwrap_or_default();
            if matches!(release.as_str(), "Update" | "Hotfix" | "Security Update") {
                continue;
            }
            let v: String = k.get_value("DisplayVersion").unwrap_or_default();
            let (n, v) = (cut(&n, 300), cut(&v, 100));
            if !seen.insert((n.to_lowercase(), v.clone())) {
                continue;
            }
            let p: String = k.get_value("Publisher").unwrap_or_default();
            let d: String = k.get_value("InstallDate").unwrap_or_default();
            out.push(json!({ "n": n, "v": v, "p": cut(&p, 200), "d": cut(&d, 20) }));
            if out.len() >= 3000 {
                return out;
            }
        }
    }
    out
}

/// Búsqueda de Windows Update con el agente COM. None si no se pudo consultar (la consola conserva lo anterior).
fn pending_updates() -> Option<Vec<Value>> {
    use std::{io::Read, os::windows::process::CommandExt, process::{Command, Stdio}};
    const SCRIPT: &str = "$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;\
$s=New-Object -ComObject Microsoft.Update.Session;\
$r=$s.CreateUpdateSearcher().Search(\"IsInstalled=0 and IsHidden=0 and Type='Software'\");\
$l=@($r.Updates|ForEach-Object{[pscustomobject]@{t=$_.Title;kb=(@($_.KBArticleIDs)-join ',');sev=[string]$_.MsrcSeverity;cat=(@($_.Categories|ForEach-Object{$_.Name})-join ', ')}});\
ConvertTo-Json -Compress -InputObject $l";
    let ps = format!("{}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into()));
    let mut child = Command::new(ps)
        .args(["-NoProfile", "-NonInteractive", "-Command", SCRIPT])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .creation_flags(0x0800_0000) // sin ventana
        .spawn()
        .map_err(|e| log::warn!("Portun: no se pudo consultar Windows Update: {e}"))
        .ok()?;
    let mut stdout = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut buf = Vec::new();
        stdout.read_to_end(&mut buf).ok();
        buf
    });
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(_)) | Err(_) => {
                log::warn!("Portun: la consulta de Windows Update falló");
                return None;
            }
            Ok(None) if start.elapsed() > UPDATES_TIMEOUT => {
                child.kill().ok();
                log::warn!("Portun: la consulta de Windows Update tardó demasiado");
                return None;
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(500)),
        }
    }
    let buf = reader.join().ok()?;
    let text = String::from_utf8_lossy(&buf);
    let text = text.trim().trim_start_matches('\u{feff}');
    let list: Vec<Value> = match serde_json::from_str::<Value>(if text.is_empty() { "[]" } else { text }) {
        Ok(Value::Array(a)) => a,
        Ok(v @ Value::Object(_)) => vec![v],
        _ => return None,
    };
    let s = |v: &Value, k: &str, max: usize| cut(v.get(k).and_then(|x| x.as_str()).unwrap_or(""), max);
    Some(
        list.iter()
            .take(500)
            .map(|u| json!({ "t": s(u, "t", 400), "kb": s(u, "kb", 100), "sev": s(u, "sev", 40), "cat": s(u, "cat", 200) }))
            .filter(|u| !u["t"].as_str().unwrap_or("").is_empty())
            .collect(),
    )
}
