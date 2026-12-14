// Transferencia de archivos desde el navegador, con el mismo protocolo que el programa (FileAction/FileResponse):
// listar carpetas, descargar archivos o carpetas (en .zip) y subir archivos a la carpeta abierta.
import { decompress as zstd } from 'fzstd';
import type { Session } from './session';
import type { Msg } from './proto';

export interface Entry { name: string; type: string; size: number; modified: number }
export interface Transfer { id: number; label: string; up: boolean; done: number; total: number; state: 'run' | 'ok' | 'error' | 'cancel'; error?: string }

export interface FileEvents {
  dir(path: string, entries: Entry[]): void;
  transfer(t: Transfer): void;
  error(text: string): void;
}

const BLOCK = 128 * 1024;
const MAX_BUFFER = 4 * 1024 * 1024;

interface DownJob { t: Transfer; files: { name: string; size: number }[]; chunks: Uint8Array[][]; name: string }
interface UpJob { t: Transfer; files: File[]; current: number; waiting: boolean; cancelled: boolean }

export class FileManager {
  private nextId = 1;
  private down = new Map<number, DownJob>();
  private up = new Map<number, UpJob>();
  path = '';

  constructor(private s: Session, private ev: FileEvents) {}

  /** separador de rutas del equipo remoto */
  get sep() { return this.s.remotePlatform === 'Windows' || /^[A-Za-z]:/.test(this.path) ? '\\' : '/'; }

  join(dir: string, name: string) {
    if (dir === '/' && this.sep === '\\') return name + '\\';           // unidad: «C:» → «C:\»
    return dir.endsWith(this.sep) ? dir + name : dir + this.sep + name;
  }

  parent(dir: string) {
    if (this.sep === '\\') {
      const t = dir.replace(/\\+$/, '');
      if (/^[A-Za-z]:$/.test(t)) return '/';                             // de «C:\» a la lista de unidades
      const i = t.lastIndexOf('\\');
      return i <= 2 ? t.slice(0, i + 1) || '/' : t.slice(0, i);
    }
    const i = dir.replace(/\/+$/, '').lastIndexOf('/');
    return i <= 0 ? '/' : dir.slice(0, i);
  }

  list(path: string) {
    this.s.send({ file_action: { read_dir: { path, include_hidden: false } } });
  }

  onMessage(m: Msg) {
    const r = m.file_response;
    const a = m.file_action;
    if (a?.send_confirm) return this.onUploadConfirm(a.send_confirm);
    if (!r) return;
    if (r.dir) {
      const job = this.down.get(r.dir.id ?? 0);
      const entries: Entry[] = (r.dir.entries ?? []).map((e: Msg) => ({
        name: e.name ?? '', type: e.entry_type ?? 'Dir', size: e.size ?? 0, modified: e.modified_time ?? 0,
      }));
      if (job && r.dir.id) {
        job.files = entries.map((e) => ({ name: e.name, size: e.size }));
        job.chunks = entries.map(() => []);
        job.t.total = entries.reduce((n, e) => n + e.size, 0);
        this.ev.transfer(job.t);
      } else {
        this.path = r.dir.path ?? '';
        this.ev.dir(this.path, entries);
      }
    } else if (r.digest) {
      if (r.digest.is_upload) {
        // el archivo ya existe en el equipo: se reemplaza
        const job = this.up.get(r.digest.id);
        if (job) this.s.send({ file_action: { send_confirm: { id: r.digest.id, file_num: r.digest.file_num ?? 0, offset_blk: 0 } } });
        if (job) void this.sendFile(job, r.digest.file_num ?? 0);
      } else if (this.down.has(r.digest.id)) {
        this.s.send({ file_action: { send_confirm: { id: r.digest.id, file_num: r.digest.file_num ?? 0, offset_blk: 0 } } });
      }
    } else if (r.block) {
      const job = this.down.get(r.block.id);
      if (!job || !r.block.data?.length) return;
      const data: Uint8Array = r.block.compressed ? zstd(r.block.data) : r.block.data;
      (job.chunks[r.block.file_num ?? 0] ??= []).push(data);
      job.t.done += data.length;
      this.ev.transfer(job.t);
    } else if (r.done) {
      const d = this.down.get(r.done.id);
      if (d) { this.down.delete(r.done.id); this.finishDownload(d); }
      const u = this.up.get(r.done.id);
      if (u) { this.up.delete(r.done.id); u.t.state = 'ok'; this.ev.transfer(u.t); this.list(this.path); }
    } else if (r.error) {
      const id = r.error.id;
      const job = this.down.get(id)?.t ?? this.up.get(id)?.t;
      const text = errorText(r.error.error ?? '');
      if (job) {
        this.down.delete(id); this.up.delete(id);
        job.state = 'error'; job.error = text; this.ev.transfer(job);
      } else this.ev.error(text);
    }
  }

  // ───── descargar ─────
  download(path: string, name: string) {
    const id = this.nextId++;
    const t: Transfer = { id, label: name, up: false, done: 0, total: 0, state: 'run' };
    this.down.set(id, { t, files: [], chunks: [], name });
    this.ev.transfer(t);
    this.s.send({ file_action: { send: { id, path, include_hidden: false, file_num: 0, file_type: 'Generic' } } });
  }

  private finishDownload(j: DownJob) {
    const single = j.files.length === 1 && !j.files[0].name;
    let blob: Blob;
    let name = j.name;
    if (single || (j.files.length === 1 && j.t.label === j.files[0].name)) blob = new Blob(j.chunks[0] as BlobPart[]);
    else {
      blob = zip(j.files.map((f, i) => ({ name: f.name.replace(/\\/g, '/'), parts: j.chunks[i] ?? [] })));
      name += '.zip';
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
    j.t.done = j.t.total;
    j.t.state = 'ok';
    this.ev.transfer(j.t);
  }

  // ───── subir ─────
  upload(files: File[]) {
    if (!files.length || !this.path || this.path === '/') { this.ev.error('Abra primero una carpeta del equipo remoto.'); return; }
    const id = this.nextId++;
    const total = files.reduce((n, f) => n + f.size, 0);
    const t: Transfer = { id, label: files.length === 1 ? files[0].name : `${files.length} archivos`, up: true, done: 0, total, state: 'run' };
    const job: UpJob = { t, files, current: 0, waiting: true, cancelled: false };
    this.up.set(id, job);
    this.ev.transfer(t);
    this.s.send({
      file_action: {
        receive: {
          id, path: this.path, file_num: 0, total_size: total,
          files: files.map((f) => ({ entry_type: 'File', name: f.name, size: f.size, modified_time: Math.floor(f.lastModified / 1000) })),
        },
      },
    });
    this.sendDigest(job);
  }

  private sendDigest(job: UpJob) {
    const f = job.files[job.current];
    job.waiting = true;
    this.s.send({
      file_response: { digest: { id: job.t.id, file_num: job.current, last_modified: Math.floor(f.lastModified / 1000), file_size: f.size } },
    });
  }

  private onUploadConfirm(c: Msg) {
    const job = this.up.get(c.id);
    if (!job || !job.waiting || (c.file_num ?? 0) !== job.current) return;
    if (c.skip === true) { job.t.done += job.files[job.current].size; return this.nextFile(job); }
    void this.sendFile(job, job.current);
  }

  private async sendFile(job: UpJob, n: number) {
    if (!job.waiting || n !== job.current) return;
    job.waiting = false;
    const f = job.files[n];
    const id = job.t.id;
    for (let o = 0; o < f.size; o += BLOCK) {
      if (job.cancelled || !this.up.has(id)) return;
      while (this.s.buffered > MAX_BUFFER) await new Promise((r) => setTimeout(r, 30));
      const data = new Uint8Array(await f.slice(o, o + BLOCK).arrayBuffer());
      this.s.send({ file_response: { block: { id, file_num: n, data, compressed: false } } });
      job.t.done += data.length;
      this.ev.transfer(job.t);
    }
    // bloque vacío: fin de este archivo
    this.s.send({ file_response: { block: { id, file_num: n, data: new Uint8Array(0), compressed: false } } });
    this.nextFile(job);
  }

  private nextFile(job: UpJob) {
    job.current += 1;
    if (job.current < job.files.length) this.sendDigest(job);
    else this.s.send({ file_response: { done: { id: job.t.id, file_num: job.files.length } } });
  }

  cancel(id: number) {
    const t = this.down.get(id)?.t ?? this.up.get(id)?.t;
    const u = this.up.get(id);
    if (u) u.cancelled = true;
    this.down.delete(id); this.up.delete(id);
    this.s.send({ file_action: { cancel: { id } } });
    if (t) { t.state = 'cancel'; this.ev.transfer(t); }
  }
}

function errorText(e: string) {
  if (/permission|denied|access/i.test(e)) return 'El equipo remoto no permite esa operación (permisos).';
  if (/one-way/i.test(e)) return 'El equipo solo permite enviar archivos en un sentido.';
  if (/not found|no such|cannot find/i.test(e)) return 'No se encontró el archivo o la carpeta.';
  if (/limit/i.test(e)) return 'Demasiados archivos en una sola transferencia.';
  return e || 'Error en la transferencia.';
}

// ───── .zip sin compresión (STORE), para descargar carpetas ─────
const CRC = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
  return t;
})();
function crc32(parts: Uint8Array[]) {
  let c = 0xffffffff;
  for (const p of parts) for (let i = 0; i < p.length; i++) c = CRC[(c ^ p[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export function zip(files: { name: string; parts: Uint8Array[] }[]): Blob {
  const out: BlobPart[] = [];
  const central: Uint8Array[] = [];
  let offset = 0;
  const enc = new TextEncoder();
  for (const f of files) {
    const name = enc.encode(f.name);
    const size = f.parts.reduce((n, p) => n + p.length, 0);
    const crc = crc32(f.parts);
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); // UTF-8
    h.setUint32(14, crc, true); h.setUint32(18, size, true); h.setUint32(22, size, true); h.setUint16(26, name.length, true);
    out.push(h.buffer, name, ...(f.parts as BlobPart[]));
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true);
    c.setUint32(16, crc, true); c.setUint32(20, size, true); c.setUint32(24, size, true); c.setUint16(28, name.length, true);
    c.setUint32(42, offset, true);
    central.push(new Uint8Array(c.buffer), name);
    offset += 30 + name.length + size;
  }
  const cdSize = central.reduce((n, p) => n + p.length, 0);
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
  e.setUint32(12, cdSize, true); e.setUint32(16, offset, true);
  return new Blob([...out, ...(central as BlobPart[]), e.buffer], { type: 'application/zip' });
}
