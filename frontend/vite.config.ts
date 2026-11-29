import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the Vite server proxies API calls and question images to the
// FastAPI backend (`uv run run.py dev` starts both; it passes the port).
const api = `http://127.0.0.1:${process.env.FB2_API_PORT ?? '8000'}`;

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api': api,
      '/images': api,
    },
  },
});
