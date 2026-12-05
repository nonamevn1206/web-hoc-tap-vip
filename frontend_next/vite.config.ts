import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: '/',
  plugins: [react()],
  build: {
    assetsDir: 'app-assets',
  },
  server: {
    host: '127.0.0.1',
    port: 8090,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8089',
        changeOrigin: false,
        timeout: 30000,
        proxyTimeout: 30000,
      },
      '/assets': {
        target: 'http://127.0.0.1:8089',
        changeOrigin: false,
        timeout: 30000,
        proxyTimeout: 30000,
      },
      '/games': {
        target: 'http://127.0.0.1:8089',
        changeOrigin: false,
        timeout: 30000,
        proxyTimeout: 30000,
      },
      '/ws': {
        target: 'ws://127.0.0.1:8089',
        ws: true,
      },
    },
  },
});
