// Grabación de la sesión: la imagen del lienzo se graba en WebM en el navegador y se sube por partes a la consola
// (/web-rec), que la guarda junto al registro de la sesión. Una grabación por conexión (cada reconexión abre otra).

export type RecPolicy = 'off' | 'optional' | 'always';

export async function recPolicy(): Promise<RecPolicy> {
  try {
    const r = await fetch('/web-rec', { cache: 'no-store', credentials: 'same-origin' });
    if (!r.ok) return 'off';
    const p = (await r.json()).policy;
    return p === 'always' || p === 'optional' ? p : 'off';
  } catch { return 'off'; }
}

export class Recorder {
  private mr: MediaRecorder | null = null;
  private id: string | null = null;
  private offset = 0;
  private chain: Promise<void> = Promise.resolve();
  private failed = false;

  constructor(private onError: (msg: string) => void) {}

  get active() { return this.mr !== null; }

  static supported() {
    return typeof MediaRecorder !== 'undefined' && typeof HTMLCanvasElement.prototype.captureStream === 'function';
  }

  async start(canvas: HTMLCanvasElement, rid: string) {
    if (this.mr || !Recorder.supported()) return false;
    const r = await fetch(`/web-rec?type=new&rid=${encodeURIComponent(rid)}`, { method: 'POST', credentials: 'same-origin' }).catch(() => null);
    if (!r?.ok) { this.onError('La consola no permitió grabar esta sesión.'); return false; }
    this.id = (await r.json()).id;
    this.offset = 0;
    this.failed = false;
    const mime = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find((m) => MediaRecorder.isTypeSupported(m));
    // 8 imágenes por segundo y ~0,8 Mbit/s: suficiente para leer la pantalla, unos 350 MB por hora como máximo
    const mr = new MediaRecorder(canvas.captureStream(8), { mimeType: mime, videoBitsPerSecond: 800_000 });
    mr.ondataavailable = (e) => { if (e.data.size) this.upload(e.data, false); };
    mr.onstop = () => this.upload(new Blob([]), true);
    mr.start(5000);   // una parte cada 5 s: si se cierra la pestaña se pierden como mucho esos segundos
    this.mr = mr;
    return true;
  }

  stop() {
    const mr = this.mr;
    this.mr = null;
    if (mr && mr.state !== 'inactive') mr.stop();
  }

  private upload(data: Blob, final: boolean) {
    const id = this.id;
    if (!id) return;
    this.chain = this.chain.then(async () => {
      if (this.failed) return;
      const body = await data.arrayBuffer();
      const r = await fetch(`/web-rec?type=${final ? 'tail' : 'part'}&id=${id}&offset=${this.offset}`, {
        method: 'POST', credentials: 'same-origin', body, keepalive: final && body.byteLength < 60_000,
      }).catch(() => null);
      if (!r?.ok) { this.failed = true; this.onError('Se interrumpió la subida de la grabación.'); return; }
      this.offset += body.byteLength;
    });
  }
}
