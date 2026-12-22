import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import legacy from '@vitejs/plugin-legacy';
import { flexGapFallback } from './flexGapFallback';

// Built bundle: assets under /static/ops_reports/, page at /reports/ (Django ops_reports app). In dev, /reports is proxied to Django.
export default defineConfig({
  base: '/static/ops_reports/',
  css: { postcss: { plugins: [flexGapFallback()] } },
  plugins: [
    react(),
    // Old phones (Android 5 and 6): a second copy of the app for browsers back to Chrome 49. Newer browsers never download it.
    legacy({ targets: ['chrome >= 49'], modernTargets: ['chrome >= 64', 'safari >= 12'], modernPolyfills: true }),
  ],
  server: {
    proxy: { '/reports/api': { target: process.env.DJANGO_URL ?? 'http://127.0.0.1:8000', changeOrigin: true } },
  },
  build: { outDir: 'dist', emptyOutDir: true, cssTarget: 'chrome49' },
});
