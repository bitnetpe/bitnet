// Sesión de control remoto desde el navegador: servidor de IDs → relay → canal cifrado → inicio de sesión
// → vídeo (WebCodecs) y entrada (ratón y teclado). El navegador no puede abrir conexiones directas,
// así que siempre va por el relay (hbbr), con WebSocket.
import sodium from 'libsodium-wrappers';
import { decompress as zstd } from 'fzstd';
import { Channel } from './channel';
import { decode, IdPk, Msg } from './proto';

export interface Endpoints {
  /** ws(s):// del servidor de IDs (hbbs, puerto 21118 o su ruta en el proxy) */
  rendezvous: string;
  /** ws(s):// del relay (hbbr, puerto 21119 o su ruta en el proxy) */
  relay: string;
  /** clave pública de hbbs en base64 */
  key: string;
}

export interface SessionEvents {
  status(text: string): void;
  error(text: string): void;
  needPassword(wrong: boolean): void;
  connected(info: { hostname: string; username: string; platform: string; width: number; height: number; displays: { name: string; width: number; height: number }[]; current: number }): void;
  /** pantalla remota activa (al cambiar de monitor) */
  display(index: number): void;
  /** retardo de ida y vuelta medido por el equipo remoto, en ms */
  delay(ms: number): void;
  frame(f: VideoFrame): void;
  /** texto copiado en el equipo remoto */
  clipboard(text: string): void;
  closed(reason: string): void;
  /** mensaje de chat del usuario del equipo remoto */
  chat?(text: string): void;
  /** mensajes de archivos (file_response / file_action), solo en sesiones de archivos */
  file?(m: Msg): void;
  /** sesión de archivos o de terminal lista (después de iniciar sesión) */
  ready?(): void;
  /** respuestas de la terminal remota (opened / data / closed / error), solo en sesiones de terminal */
  terminal?(r: Msg): void;
  /** formato del sonido remoto y sus tramas (Opus) */
  audioFormat?(f: { sampleRate: number; channels: number }): void;
  audio?(data: Uint8Array): void;
}

/** Credencial reutilizable para abrir otra conexión al mismo equipo sin volver a pedir la contraseña:
 *  sha256(contraseña + sal). La contraseña en claro no se guarda. */
export interface Credential { salt: string; p1: Uint8Array | null }

const VERSION = '1.5.5';

async function sha256(...parts: (string | Uint8Array)[]): Promise<Uint8Array> {
  const chunks = parts.map((p) => (typeof p === 'string' ? new TextEncoder().encode(p) : p));
  const all = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  return new Uint8Array(await crypto.subtle.digest('SHA-256', all));
}

export class Session {
  private ch: Channel | null = null;
  private hash: Msg | null = null;
  private decoder: VideoDecoder | null = null;
  private codec = '';
  private waitingKey = true;
  private display = { x: 0, y: 0, width: 0, height: 0 };
  private platform = '';
  private quality: 'Best' | 'Balanced' | 'Low' = 'Balanced';
  private stopped = false;
  private cred: Credential | null = null;
  private audioOn = false;

  constructor(private ep: Endpoints, private id: string, private myName: string, private ev: SessionEvents,
    private kind: 'remote' | 'files' | 'terminal' = 'remote', private reuse: Credential | null = null) {}

  /** para abrir la sesión de archivos con la misma contraseña */
  get credential() { return this.cred; }

  send(m: Msg) { this.ch?.send(m); }
  get buffered() { return this.ch?.buffered ?? 0; }

  async start() {
    try {
      await sodium.ready;
      await this.run();
    } catch (e) {
      if (!this.stopped) this.ev.error(e instanceof Error ? e.message : String(e));
    }
  }

  stop() {
    this.stopped = true;
    this.ch?.close();
    this.decoder?.close();
  }

  private async run() {
    this.ev.status('Buscando el equipo…');
    const rs = await Channel.open(this.ep.rendezvous);
    rs.sendRendezvous({
      punch_hole_request: {
        id: this.id, licence_key: this.ep.key, conn_type: this.connType, nat_type: 'SYMMETRIC',
        version: VERSION, force_relay: true,
      },
    });
    let rr: Msg | undefined;
    for (;;) {
      const m = await rs.nextRendezvous(20000);
      if (m.punch_hole_response) {
        const p = m.punch_hole_response;
        rs.close();
        if (p.other_failure) throw new Error(p.other_failure);
        const why: Record<string, string> = {
          ID_NOT_EXIST: 'Ese ID no existe en el servidor de Portun.',
          OFFLINE: 'El equipo está apagado o sin conexión.',
          LICENSE_MISMATCH: 'La clave del servidor no coincide.',
          LICENSE_OVERUSE: 'El servidor rechazó la conexión.',
        };
        throw new Error(why[p.failure ?? 'ID_NOT_EXIST'] ?? 'El servidor rechazó la conexión.');
      }
      if (m.relay_response) { rr = m.relay_response; break; }
    }
    rs.close();
    if (rr!.refuse_reason) throw new Error(rr!.refuse_reason);
    if (!rr!.version) throw new Error('La versión del programa remoto no admite conexiones web.');

    this.ev.status('Conectando por el relay…');
    const ch = await Channel.open(this.ep.relay);
    this.ch = ch;
    ch.onClose = (r) => { if (!this.stopped) { this.stopped = true; this.ev.closed(r); } };
    ch.sendRendezvous({ request_relay: { licence_key: this.ep.key, uuid: rr!.uuid, id: this.id, conn_type: this.connType } });
    await this.secure(rr!.pk);
    this.ev.status('Esperando al equipo remoto…');
    await this.loop();
  }

  /** Comprueba la identidad del equipo (firmada por el servidor y por el propio equipo) y acuerda la clave. */
  private async secure(signedPk: Uint8Array | undefined) {
    const ch = this.ch!;
    let peerSignPk: Uint8Array | null = null;
    if (signedPk?.length) {
      try {
        const idpk = decode(IdPk, sodium.crypto_sign_open(signedPk, sodium.from_base64(this.ep.key, sodium.base64_variants.ORIGINAL)));
        if (idpk.id === this.id && idpk.pk?.length === 32) peerSignPk = idpk.pk;
      } catch { /* firma no válida */ }
    }
    if (!peerSignPk) throw new Error('No se pudo comprobar la identidad del equipo (clave del servidor incorrecta).');
    const m = await ch.next();
    if (!m.signed_id) throw new Error('Respuesta inesperada del equipo al cifrar la conexión.');
    let theirs: Msg;
    try {
      theirs = decode(IdPk, sodium.crypto_sign_open(m.signed_id.id, peerSignPk));
    } catch { throw new Error('La firma del equipo no coincide: conexión rechazada.'); }
    if (theirs.id !== this.id || theirs.pk?.length !== 32) throw new Error('Identidad del equipo no válida.');
    const mine = sodium.crypto_box_keypair();
    const key = sodium.crypto_secretbox_keygen();
    const sealed = sodium.crypto_box_easy(key, new Uint8Array(24), theirs.pk, mine.privateKey);
    // kx_version 0: clave única para los dos sentidos (el equipo lo acepta; la versión 1 divide la clave).
    ch.send({ public_key: { asymmetric_value: mine.publicKey, symmetric_value: sealed } });
    ch.setKey(key);
  }

  private get connType() { return this.kind === 'files' ? 'FILE_TRANSFER' : this.kind === 'terminal' ? 'TERMINAL' : 'DEFAULT_CONN'; }

  login(password: string) {
    void this.sendLogin(password);
  }

  private async sendLogin(password: string | null, p1Given?: Uint8Array | null) {
    if (!this.hash) return;
    const salt = this.hash.salt ?? '';
    // sin contraseña (null): el equipo remoto pregunta a su usuario si acepta
    const p1 = p1Given !== undefined ? p1Given : password === null ? null : await sha256(password, salt);
    const p2 = p1 ? await sha256(p1, this.hash.challenge ?? '') : new Uint8Array(0);
    this.cred = { salt, p1 };
    this.ev.status(p1 ? 'Iniciando sesión…' : 'Esperando que el usuario del equipo acepte…');
    const base = { username: this.id, password: p2, my_id: 'web', my_name: this.myName, version: VERSION, my_platform: 'Web' };
    this.ch?.send({
      login_request: this.kind === 'files'
        ? { ...base, file_transfer: { dir: '', show_hidden: false } }
        // terminal con el usuario de la sesión abierta en el equipo; no persistente: se cierra al salir
        : this.kind === 'terminal' ? { ...base, terminal: { service_id: '' }, option: { terminal_persistent: 'No' } }
        : {
          ...base, video_ack_required: true,
          option: {
            supported_decoding: { ability_vp9: 1, ability_h264: 1, prefer: 'VP9' }, image_quality: this.quality,
            disable_audio: this.audioOn ? 'No' : 'Yes',
          },
        },
    });
  }

  private async loop() {
    const ch = this.ch!;
    for (;;) {
      const m = await ch.next(0);
      if (m.hash) {
        this.hash = m.hash;
        // otra conexión al mismo equipo: la sal no cambia, se reutiliza la credencial
        if (this.reuse && this.reuse.salt === (m.hash.salt ?? '')) { const r = this.reuse; this.reuse = null; void this.sendLogin(null, r.p1); }
        else this.ev.needPassword(false);
      }
      else if (m.login_response) {
        const r = m.login_response;
        if (r.error) {
          if (/wrong password/i.test(r.error)) this.ev.needPassword(true);
          else this.ev.error(r.error);
        } else if (r.peer_info) {
          if (this.kind !== 'remote') { this.platform = r.peer_info.platform ?? ''; this.ev.ready?.(); }
          else this.onPeerInfo(r.peer_info);
        }
      }
      else if (m.video_frame) this.onVideo(m.video_frame);
      else if (m.test_delay) {
        if (!m.test_delay.from_client) ch.send({ test_delay: m.test_delay });
        if (m.test_delay.last_delay) this.ev.delay(m.test_delay.last_delay);
      }
      else if (m.file_response || m.file_action) this.ev.file?.(m);
      else if (m.terminal_response) this.ev.terminal?.(m.terminal_response);
      else if (m.audio_frame) { if (this.audioOn && m.audio_frame.data?.length) this.ev.audio?.(m.audio_frame.data); }
      else if (m.clipboard) this.onClipboard([m.clipboard]);
      else if (m.multi_clipboards) this.onClipboard(m.multi_clipboards.clipboards ?? []);
      else if (m.misc) {
        if (m.misc.close_reason) { this.ev.error(m.misc.close_reason); this.stop(); return; }
        if (m.misc.chat_message?.text) this.ev.chat?.(m.misc.chat_message.text);
        if (m.misc.audio_format) this.ev.audioFormat?.({ sampleRate: m.misc.audio_format.sample_rate ?? 48000, channels: m.misc.audio_format.channels ?? 2 });
        if (m.misc.switch_display) { this.setDisplay(m.misc.switch_display); this.ev.display(m.misc.switch_display.display ?? 0); }
      }
      else if (m.message_box) this.ev.error([m.message_box.title, m.message_box.text].filter(Boolean).join(': '));
    }
  }

  private onPeerInfo(pi: Msg) {
    this.platform = pi.platform ?? '';
    // Windows con varias sesiones (p. ej. una sesión RDP abierta): el equipo espera que se elija una.
    // Se comparte la sesión donde ya corre el programa, sin cambiar a la consola ni pedir contraseña.
    const ws = pi.windows_sessions;
    if (ws?.sessions?.length) this.send({ misc: { selected_sid: ws.current_sid ?? 0 } });
    const list: Msg[] = pi.displays ?? [];
    const d = list[pi.current_display ?? 0] ?? list[0];
    if (!d) { this.ev.error('El equipo remoto no tiene pantallas.'); return; }
    this.setDisplay(d);
    this.ev.connected({
      hostname: pi.hostname ?? '', username: pi.username ?? '', platform: this.platform,
      width: this.display.width, height: this.display.height,
      displays: list.map((x) => ({ name: x.name ?? '', width: x.width ?? 0, height: x.height ?? 0 })), current: pi.current_display ?? 0,
    });
    this.ev.status('Conectado. Esperando imagen…');
  }

  private setDisplay(d: Msg) {
    this.display = { x: d.x ?? 0, y: d.y ?? 0, width: d.width ?? 0, height: d.height ?? 0 };
    this.waitingKey = true;
  }

  private onVideo(vf: Msg) {
    const kinds: [string, string][] = [['vp9s', 'vp09.00.10.08'], ['h264s', 'avc1.42E01F'], ['av1s', 'av01.0.05M.08'], ['vp8s', 'vp8']];
    const k = kinds.find(([f]) => vf[f]);
    if (!k) return;
    const [field, codec] = k;
    if (!this.decoder || this.decoder.state === 'closed' || this.codec !== codec) {
      this.decoder?.close();
      this.decoder = new VideoDecoder({
        output: (frame) => this.ev.frame(frame),
        error: (e) => { console.error('decoder', e); this.waitingKey = true; this.decoder = null; },
      });
      this.decoder.configure({ codec, optimizeForLatency: true });
      this.codec = codec;
      this.waitingKey = true;
    }
    for (const f of vf[field].frames ?? []) {
      if (this.waitingKey && !f.key) continue;
      this.waitingKey = false;
      try {
        this.decoder.decode(new EncodedVideoChunk({ type: f.key ? 'key' : 'delta', timestamp: (f.pts ?? 0) * 1000, data: f.data }));
      } catch (e) { console.error(e); this.waitingKey = true; }
    }
    this.ch?.send({ misc: { video_received: true } });
    if (this.waitingKey) this.ch?.send({ misc: { refresh_video: true } });
  }

  // ───── portapapeles (solo texto) ─────
  private onClipboard(list: Msg[]) {
    const c = list.find((x) => (x.format ?? 'Text') === 'Text' && x.content?.length);
    if (!c) return;
    try {
      const bytes: Uint8Array = c.compress ? zstd(c.content) : c.content;
      this.ev.clipboard(new TextDecoder().decode(bytes));
    } catch (e) { console.error('portapapeles', e); }
  }

  /** Copia el texto al portapapeles del equipo remoto (el equipo lo pega con Ctrl+V). */
  setRemoteClipboard(text: string) {
    if (!text) return;
    this.ch?.send({ multi_clipboards: { clipboards: [{ compress: false, content: new TextEncoder().encode(text), format: 'Text' }] } });
  }

  // ───── entrada ─────
  /** x, y relativos a la imagen (0..1). type: 0 mover, 1 pulsar, 2 soltar; button: 1 izq., 2 der., 4 central */
  mouse(type: number, button: number, rx: number, ry: number, mods: string[] = []) {
    const x = Math.round(this.display.x + rx * this.display.width);
    const y = Math.round(this.display.y + ry * this.display.height);
    this.ch?.send({ mouse_event: { mask: type | (button << 3), x, y, modifiers: mods } });
  }

  wheel(dy: number, dx = 0) {
    this.ch?.send({ mouse_event: { mask: 3, x: dx, y: dy } });
  }

  /** Tecla especial (ControlKey) o carácter, como pulsación completa o como bajar/subir. */
  key(k: { control?: string; chr?: string; seq?: string }, mods: string[], phase: 'press' | 'down' | 'up' = 'press') {
    const e: Msg = { modifiers: mods, mode: 'Legacy' };
    if (phase === 'press') e.press = true; else e.down = phase === 'down';
    if (k.control) e.control_key = k.control;
    else if (k.seq) e.seq = k.seq;
    else if (k.chr) e.chr = k.chr.codePointAt(0);
    this.ch?.send({ key_event: e });
  }

  ctrlAltDel() {
    if (this.platform === 'Windows') this.ch?.send({ key_event: { down: true, control_key: 'CtrlAltDel' } });
    else this.key({ control: 'Delete' }, ['Control', 'Alt']);
  }

  refresh() { this.ch?.send({ misc: { refresh_video: true } }); }

  // ───── opciones de la sesión ─────
  /** Cambia a otro monitor del equipo remoto (el equipo responde con su posición y tamaño). */
  switchDisplay(index: number) {
    this.ch?.send({ misc: { switch_display: { display: index } } });
    this.waitingKey = true;
  }

  /** Calidad de imagen: Best (nitidez), Balanced, Low (conexiones lentas). */
  setQuality(q: 'Best' | 'Balanced' | 'Low') {
    this.quality = q;
    this.ch?.send({ misc: { option: { image_quality: q } } });
  }

  /** Sonido del equipo remoto: apagado de inicio para no gastar ancho de banda. */
  setAudio(on: boolean) {
    this.audioOn = on;
    this.ch?.send({ misc: { option: { disable_audio: on ? 'No' : 'Yes' } } });
  }

  get remotePlatform() { return this.platform; }

  chat(text: string) { if (text) this.ch?.send({ misc: { chat_message: { text } } }); }

  /** Reinicia el equipo remoto (necesita el permiso «reiniciar» en el equipo). */
  restartRemote() { this.ch?.send({ misc: { restart_remote_device: true } }); }

  /** Bloquea la sesión de Windows del equipo cuando el técnico se desconecta. */
  lockAfter(on: boolean) { this.ch?.send({ misc: { option: { lock_after_session_end: on ? 'Yes' : 'No' } } }); }

  /** Bloquea el teclado y el ratón del usuario remoto mientras dure la sesión (solo Windows). */
  blockInput(on: boolean) {
    this.ch?.send({ misc: { option: { block_input: on ? 'Yes' : 'No' } } });
  }
}

