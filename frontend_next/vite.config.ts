import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: '/',
  plugins: [react()],
  build: {
    assetsDir: 'app-assets',
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          if (id.includes('/react/') || id.includes('\\react\\') || id.includes('/react-dom/') || id.includes('\\react-dom\\') || id.includes('/scheduler/') || id.includes('\\scheduler\\')) {
            return 'vendor-react';
          }
          if (id.includes('framer-motion')) {
            return 'vendor-motion';
          }
          if (id.includes('lucide-react')) {
            return 'vendor-icons';
          }
          if (id.includes('/three/') || id.includes('\\three\\')) {
            return 'vendor-three';
          }
          if (id.includes('tesseract')) {
            return 'vendor-ocr';
          }
          if (id.includes('phaser')) {
            return 'vendor-phaser';
          }
          return undefined;
        },
      },
    },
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
