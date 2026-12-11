// Sonido del equipo remoto: tramas Opus → AudioDecoder (WebCodecs) → AudioContext, en cola con poco retardo.
export class AudioPlayer {
  private ctx: AudioContext | null = null;
  private dec: AudioDecoder | null = null;
  private at = 0;
  private ts = 0;
  private fmt = { sampleRate: 48000, channels: 2 };

  /** llamar desde un clic: el navegador solo deja sonar audio tras un gesto del usuario */
  unlock() {
    this.ctx ??= new AudioContext({ latencyHint: 'interactive' });
    void this.ctx.resume();
  }

  format(f: { sampleRate: number; channels: number }) {
    this.fmt = f;
    this.dec?.close();
    this.dec = null;
  }

  push(data: Uint8Array) {
    if (!this.ctx || typeof AudioDecoder === 'undefined') return;
    if (!this.dec || this.dec.state === 'closed') {
      this.dec = new AudioDecoder({ output: (a) => this.play(a), error: (e) => { console.error('audio', e); this.dec = null; } });
      this.dec.configure({ codec: 'opus', sampleRate: this.fmt.sampleRate, numberOfChannels: this.fmt.channels });
    }
    this.dec.decode(new EncodedAudioChunk({ type: 'key', timestamp: this.ts, data }));
    this.ts += 10_000;
  }

  private play(a: AudioData) {
    const ctx = this.ctx!;
    const buf = ctx.createBuffer(a.numberOfChannels, a.numberOfFrames, a.sampleRate);
    for (let c = 0; c < a.numberOfChannels; c++) a.copyTo(buf.getChannelData(c), { planeIndex: c, format: 'f32-planar' });
    a.close();
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(ctx.destination);
    const now = ctx.currentTime;
    // si la cola se atrasa más de 0,3 s, se descarta lo acumulado para no oír con retraso
    if (this.at < now || this.at > now + 0.3) this.at = now + 0.05;
    src.start(this.at);
    this.at += buf.duration;
  }

  stop() {
    this.dec?.close(); this.dec = null;
    void this.ctx?.close(); this.ctx = null;
    this.at = 0;
  }
}
