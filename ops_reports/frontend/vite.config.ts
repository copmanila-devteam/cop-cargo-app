import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Built bundle: assets under /static/ops_reports/, page at /ops-reports/ (Django ops_reports app). In dev, /ops-reports is proxied to Django.
export default defineConfig({
  base: '/static/ops_reports/',
  plugins: [react()],
  server: {
    proxy: { '/ops-reports/api': { target: process.env.DJANGO_URL ?? 'http://127.0.0.1:8000', changeOrigin: true } },
  },
  build: { outDir: 'dist', emptyOutDir: true },
});
