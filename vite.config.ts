import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  resolve: { dedupe: ['react', 'react-dom', 'react-router-dom'] },
  preview: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  plugins: [tailwindcss()],
  server: { watch:{ignored:['**/.venv/**','**/tmp/**','**/test-results/**','**/__pycache__/**','**/*.db*']},
    fs:{deny:['.env','.env.*','**/.env*','**/*.{crt,pem,db,sqlite3}','**/.git/**','**/.venv/**','**/tmp/**']}, proxy: { '/api': process.env.INTELLIGENCE_BACKEND_URL || 'http://127.0.0.1:8000' } },
});
