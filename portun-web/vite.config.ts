import { defineConfig } from 'vite';
// Los .proto se leen del propio repositorio (libs/), sin copiarlos.
export default defineConfig({
  base: './',
  server: { port: 5199, fs: { allow: ['..'] } },
  build: { outDir: 'dist', assetsInlineLimit: 0 },
});
