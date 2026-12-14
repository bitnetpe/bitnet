// Un WebSocket que lleva un mensaje protobuf por trama, cifrado con secretbox una vez acordada la clave
// (el mismo esquema que FramedStream de hbb_common: nonce = contador de 64 bits en little endian).
import sodium from 'libsodium-wrappers';
import { decode, encode, Message, Msg, RendezvousMessage } from './proto';

function nonce(n: number): Uint8Array {
  const b = new Uint8Array(24);
  new DataView(b.buffer).setBigUint64(0, BigInt(n), true);
  return b;
}

export class Channel {
  private ws: WebSocket;
  private queue: Uint8Array[] = [];
  private waiters: ((b: Uint8Array | null) => void)[] = [];
  private closed: string | null = null;
  private key: Uint8Array | null = null;
  private sent = 0;
  private recv = 0;
  onClose: (reason: string) => void = () => {};

  private constructor(ws: WebSocket) {
    this.ws = ws;
    ws.binaryType = 'arraybuffer';
    ws.onmessage = (e) => {
      let b: Uint8Array = new Uint8Array(e.data as ArrayBuffer);
      if (this.key && b.length > 1) {
        this.recv += 1;
        b = sodium.crypto_secretbox_open_easy(b, nonce(this.recv), this.key);
      }
      const w = this.waiters.shift();
      if (w) w(b); else this.queue.push(b);
    };
    ws.onclose = (e) => {
      this.closed = e.reason || `conexión cerrada (${e.code})`;
      this.waiters.splice(0).forEach((w) => w(null));
      this.onClose(this.closed);
    };
  }

  static open(url: string, timeoutMs = 12000): Promise<Channel> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      const t = setTimeout(() => { ws.close(); reject(new Error('Tiempo de espera agotado al conectar con ' + url)); }, timeoutMs);
      ws.onopen = () => { clearTimeout(t); resolve(new Channel(ws)); };
      ws.onerror = () => { clearTimeout(t); reject(new Error('No se pudo conectar con ' + url)); };
    });
  }

  setKey(key: Uint8Array) { this.key = key; }

  /** bytes aún sin enviar (para no llenar la memoria al subir archivos) */
  get buffered() { return this.ws.bufferedAmount; }

  private sendRaw(b: Uint8Array) {
    if (this.key) {
      this.sent += 1;
      b = sodium.crypto_secretbox_easy(b, nonce(this.sent), this.key);
    }
    this.ws.send(b);
  }

  send(m: Msg) { this.sendRaw(encode(Message, m)); }
  sendRendezvous(m: Msg) { this.ws.send(encode(RendezvousMessage, m)); }

  private nextRaw(timeoutMs: number): Promise<Uint8Array> {
    const b = this.queue.shift();
    if (b) return Promise.resolve(b);
    if (this.closed) return Promise.reject(new Error(this.closed));
    return new Promise((resolve, reject) => {
      const t = timeoutMs > 0 ? setTimeout(() => {
        this.waiters = this.waiters.filter((w) => w !== cb);
        reject(new Error('Tiempo de espera agotado'));
      }, timeoutMs) : undefined;
      const cb = (x: Uint8Array | null) => { clearTimeout(t); x ? resolve(x) : reject(new Error(this.closed || 'conexión cerrada')); };
      this.waiters.push(cb);
    });
  }

  async next(timeoutMs = 12000): Promise<Msg> {
    for (;;) {
      const b = await this.nextRaw(timeoutMs);
      if (b.length > 1) return decode(Message, b);   // tramas de 0-1 bytes: latidos del relay
    }
  }

  async nextRendezvous(timeoutMs = 12000): Promise<Msg> {
    return decode(RendezvousMessage, await this.nextRaw(timeoutMs));
  }

  close() { if (!this.closed) { this.closed = 'cerrada'; this.ws.close(); } }
}
