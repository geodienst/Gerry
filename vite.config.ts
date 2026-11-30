// Builds site/ into dist/, a folder of static files that any web server can host: the front page (index.html) and
// the same page in 2016-2020/, which shared links since November 30, 2026 name.
// Relative asset paths (base './') let the pages run from a subfolder as well as from the domain root.
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const page = (path: string) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig({
  root: 'site',
  base: './',
  publicDir: 'public',
  build: {
    outDir: '../dist',
    emptyOutDir: true,
    assetsInlineLimit: 0,
    rollupOptions: { input: { main: page('./site/index.html'), legacy: page('./site/2016-2020/index.html') } },
  },
  server: { host: '127.0.0.1', port: 8000 },
  preview: { host: '127.0.0.1', port: 8000 },
});
