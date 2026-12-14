// Portun: ejecución de scripts firmados por la consola (Windows, servicio como SYSTEM). Lo usa src/hbbs_http/sync.rs.
use hbb_common::{log, sodiumoxide::crypto::{hash::sha256, sign}};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    collections::VecDeque,
    io::{Read, Write},
    sync::Mutex,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

/// Clave pública Ed25519 de la consola (base64, 32 bytes). Vacía: la ejecución remota queda desactivada.
const PUBKEY_B64: &str = "dpBWa5LBNQxcGYzHCqrrh1u7mX3j0ni+s4hxKPOhfwI=";
const OUTPUT_MAX: usize = 64 * 1024;
static SEEN: Mutex<VecDeque<String>> = Mutex::new(VecDeque::new());

pub fn enabled() -> bool {
    !PUBKEY_B64.is_empty() && !PUBKEY_B64.starts_with('@')
}

#[derive(Deserialize, Clone)]
pub struct Job {
    pub id: String,
    rid: String,
    exp: i64,
    shell: String,
    timeout: u64,
    body: String,
    sig: String,
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Comprueba la orden. Si es válida, queda anotada para no repetirla.
pub fn verify(job: &Job, my_id: &str) -> Result<(), String> {
    if !enabled() {
        return Err("ejecución remota desactivada en este programa".into());
    }
    if job.id.len() != 36 || !job.id.chars().all(|c| c.is_ascii_hexdigit() || c == '-') {
        return Err("identificador no válido".into());
    }
    if job.rid != my_id {
        return Err("la orden es para otro equipo".into());
    }
    let now = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(0);
    if now > job.exp {
        return Err("la orden caducó".into());
    }
    if job.shell != "powershell" && job.shell != "cmd" {
        return Err("intérprete no admitido".into());
    }
    if !(10..=3600).contains(&job.timeout) {
        return Err("tiempo máximo fuera de rango".into());
    }
    let msg = format!(
        "portun-exec-v1\n{}\n{}\n{}\n{}\n{}\n{}",
        job.id, job.rid, job.exp, job.shell, job.timeout, hex(&sha256::hash(job.body.as_bytes()).0)
    );
    let pk = crate::decode64(PUBKEY_B64).ok().and_then(|b| sign::PublicKey::from_slice(&b)).ok_or("clave pública no válida")?;
    let raw = crate::decode64(&job.sig).map_err(|_| "firma no válida".to_string())?;
    let sig = <sign::Signature as TryFrom<&[u8]>>::try_from(&raw[..]).map_err(|_| "firma no válida".to_string())?;
    if !sign::verify_detached(&sig, msg.as_bytes(), &pk) {
        return Err("firma no válida".into());
    }
    let mut seen = SEEN.lock().map_err(|_| "estado interno".to_string())?;
    if seen.contains(&job.id) {
        return Err("orden repetida".into());
    }
    seen.push_back(job.id.clone());
    while seen.len() > 500 {
        seen.pop_front();
    }
    Ok(())
}

fn cut(s: String) -> String {
    if s.len() <= OUTPUT_MAX {
        return s;
    }
    let mut end = OUTPUT_MAX;
    while !s.is_char_boundary(end) {
        end -= 1;
    }
    format!("{}\n… (recortado)", &s[..end])
}

/// Ejecuta la orden ya verificada y devuelve el cuerpo para /api/portun_exec_result (sin id del equipo ni uuid).
pub fn run(job: &Job) -> Value {
    match run_inner(job) {
        Ok((exit, timed_out, out, err)) => json!({ "id": job.id, "exit": exit, "timed_out": timed_out, "stdout": cut(out), "stderr": cut(err) }),
        Err(e) => json!({ "id": job.id, "exit": Value::Null, "stdout": "", "stderr": "", "error": e }),
    }
}

fn run_inner(job: &Job) -> Result<(Option<i32>, bool, String, String), String> {
    use std::{os::windows::process::CommandExt, process::{Command, Stdio}};
    let base = std::env::var("ProgramData").unwrap_or_else(|_| "C:\\ProgramData".into());
    let dir = std::path::Path::new(&base).join(crate::get_app_name()).join("exec");
    std::fs::create_dir_all(&dir).map_err(|e| format!("no se pudo crear la carpeta de trabajo: {e}"))?;
    let ext = if job.shell == "cmd" { "cmd" } else { "ps1" };
    let path = dir.join(format!("{}.{}", job.id, ext));
    let body = job.body.replace("\r\n", "\n").replace('\n', "\r\n");
    let content: Vec<u8> = if job.shell == "cmd" {
        format!("@chcp 65001 >nul\r\n{body}").into_bytes()
    } else {
        // UTF-8 con BOM (PowerShell 5.1) y salida en UTF-8
        let mut v = vec![0xEF, 0xBB, 0xBF];
        v.extend(format!("$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8\r\n{body}").into_bytes());
        v
    };
    {
        // archivo nuevo: si ya existe alguien lo puso ahí, y no se ejecuta
        let mut f = std::fs::OpenOptions::new().write(true).create_new(true).open(&path).map_err(|e| format!("no se pudo escribir el script: {e}"))?;
        f.write_all(&content).map_err(|e| format!("no se pudo escribir el script: {e}"))?;
    }
    let sysroot = std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into());
    let mut cmd = if job.shell == "cmd" {
        let mut c = Command::new(format!("{sysroot}\\System32\\cmd.exe"));
        c.arg("/d").arg("/c").arg(&path);
        c
    } else {
        let mut c = Command::new(format!("{sysroot}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"));
        c.args(["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]).arg(&path);
        c
    };
    let mut child = cmd
        .current_dir(&dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .creation_flags(0x0800_0000)
        .spawn()
        .map_err(|e| {
            std::fs::remove_file(&path).ok();
            format!("no se pudo iniciar el intérprete: {e}")
        })?;
    let mut so = child.stdout.take();
    let mut se = child.stderr.take();
    let ro = std::thread::spawn(move || { let mut b = Vec::new(); if let Some(s) = so.as_mut() { s.take(OUTPUT_MAX as u64 * 4).read_to_end(&mut b).ok(); } b });
    let re = std::thread::spawn(move || { let mut b = Vec::new(); if let Some(s) = se.as_mut() { s.take(OUTPUT_MAX as u64 * 4).read_to_end(&mut b).ok(); } b });
    let start = Instant::now();
    let limit = Duration::from_secs(job.timeout);
    let (exit, timed_out) = loop {
        match child.try_wait() {
            Ok(Some(st)) => break (st.code(), false),
            Ok(None) if start.elapsed() > limit => {
                // el árbol completo: el intérprete y lo que haya lanzado
                Command::new(format!("{sysroot}\\System32\\taskkill.exe")).args(["/T", "/F", "/PID", &child.id().to_string()])
                    .creation_flags(0x0800_0000).stdout(Stdio::null()).stderr(Stdio::null()).status().ok();
                child.kill().ok();
                child.wait().ok();
                break (None, true);
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(250)),
            Err(e) => {
                log::warn!("Portun: script {}: {e}", job.id);
                break (None, false);
            }
        }
    };
    let out = String::from_utf8_lossy(&ro.join().unwrap_or_default()).into_owned();
    let err = String::from_utf8_lossy(&re.join().unwrap_or_default()).into_owned();
    std::fs::remove_file(&path).ok();
    log::info!("Portun: script {} terminado (código {:?}, tiempo agotado: {timed_out})", job.id, exit);
    Ok((exit, timed_out, out, err))
}
