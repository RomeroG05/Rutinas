import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// La compilación va directa a backend/frontend_dist, que es lo que sirve Django.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../backend/frontend_dist", emptyOutDir: true },
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
});
