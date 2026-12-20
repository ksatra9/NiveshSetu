import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwind()],
  server: { proxy: { "/agent-api": { target: "http://127.0.0.1:8001", rewrite: path => path.replace(/^\/agent-api/, "/api") }, "/api": "http://127.0.0.1:8000" } },
  build: {
    rollupOptions: {
      output: {
        onlyExplicitManualChunks: true,
        manualChunks(id) {
          if (id.includes("/node_modules/d3-")) return "chart-math";
        },
      },
    },
  },
});
