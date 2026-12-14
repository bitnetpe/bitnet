// Terminal remota: una conexión aparte (tipo TERMINAL) que abre la consola de comandos del equipo con el usuario
// de su sesión, sin tomar la pantalla. La salida llega como bytes (a veces comprimidos con zstd) y se pinta con xterm.js.
import { Terminal } from '@xterm/xterm';
import { FitAddon } from '@xterm/addon-fit';
import '@xterm/xterm/css/xterm.css';
import { decompress as zstd } from 'fzstd';
import type { Session } from './session';
import type { Msg } from './proto';

const TID = 1;
const enc = new TextEncoder();

/** xterm.js crea elementos <style>: se les pone el nonce de la página para que la política de contenido los acepte. */
export function allowNoncedStyles() {
  const nonce = document.querySelector<HTMLMetaElement>('meta[name="csp-nonce"]')?.content;
  if (!nonce || nonce.startsWith('__')) return;
  const create = Document.prototype.createElement;
  Document.prototype.createElement = function (this: Document, tag: string, opts?: ElementCreationOptions) {
    const el = create.call(this, tag, opts);
    if (tag.toLowerCase() === 'style') (el as HTMLStyleElement).nonce = nonce;
    return el;
  } as typeof Document.prototype.createElement;
}

export class RemoteTerminal {
  readonly term: Terminal;
  private fit = new FitAddon();
  private opened = false;
  private ro: ResizeObserver;

  private s: Session | null = null;

  constructor(box: HTMLElement, private onInfo: (t: string) => void) {
    this.term = new Terminal({
      cursorBlink: true, fontSize: 14, scrollback: 5000, convertEol: false,
      fontFamily: 'Cascadia Mono, Consolas, "DejaVu Sans Mono", monospace',
      theme: { background: '#0b1622', foreground: '#e6edf3' },
    });
    this.term.loadAddon(this.fit);
    this.term.open(box);
    this.fit.fit();
    this.term.onData((d) => { if (this.opened) this.s?.send({ terminal_action: { data: { terminal_id: TID, data: enc.encode(d) } } }); });
    this.term.onResize(({ rows, cols }) => { if (this.opened) this.s?.send({ terminal_action: { resize: { terminal_id: TID, rows, cols } } }); });
    this.ro = new ResizeObserver(() => { try { this.fit.fit(); } catch { /* oculto */ } });
    this.ro.observe(box);
  }

  /** La conexión de terminal con el equipo (una por ventana). */
  attach(s: Session) { this.s = s; }

  /** Tras iniciar sesión: pide abrir la terminal con el tamaño visible. */
  open() {
    try { this.fit.fit(); } catch { /* oculto */ }
    this.s?.send({ terminal_action: { open: { terminal_id: TID, rows: this.term.rows, cols: this.term.cols } } });
    this.onInfo('Abriendo la terminal…');
  }

  onResponse(r: Msg) {
    if (r.opened) {
      if (!r.opened.success) { this.onInfo(`No se pudo abrir la terminal: ${r.opened.message || 'el equipo la rechazó'}`); return; }
      this.opened = true;
      this.onInfo('');
      this.term.focus();
    } else if (r.data) {
      const d: Uint8Array = r.data.data ?? new Uint8Array(0);
      this.term.write(r.data.compressed ? zstd(d) : d);
    } else if (r.closed) {
      this.opened = false;
      this.term.write(`\r\n\x1b[90m[la terminal se cerró${r.closed.exit_code ? ` · código ${r.closed.exit_code}` : ''}]\x1b[0m\r\n`);
      this.onInfo('La terminal se cerró.');
    } else if (r.error) {
      this.onInfo(`Terminal: ${r.error.message ?? 'error'}`);
    }
  }

  close() {
    if (this.opened) this.s?.send({ terminal_action: { close: { terminal_id: TID } } });
    this.opened = false;
    this.ro.disconnect();
    this.term.dispose();
  }
}
