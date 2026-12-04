
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

if (process.env.VERCEL_ENV === 'production') {
  const apiBase = process.env.VITE_API_BASE_URL;
  let apiUrl: URL | undefined;

  try {
    apiUrl = apiBase ? new URL(apiBase) : undefined;
  } catch {
    throw new Error(
      'Production Vercel builds require VITE_API_BASE_URL to be a valid HTTPS origin.'
    );
  }

  if (
    !apiUrl ||
    apiUrl.protocol !== 'https:' ||
    apiUrl.hostname === 'localhost' ||
    apiUrl.hostname === '127.0.0.1' ||
    apiUrl.pathname !== '/' ||
    apiUrl.search ||
    apiUrl.hash
  ) {
    throw new Error(
      'Production Vercel builds require VITE_API_BASE_URL to be an HTTPS API origin without a path.'
    );
  }
}

export default defineConfig({
  plugins: [react()],

  resolve: {
    alias: {
      '@': path.resolve(process.cwd(), 'src'),
    },
  },

  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },

  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
});
