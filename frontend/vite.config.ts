import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In local dev, /api is proxied to the FastAPI backend on :8000.
// In Docker, nginx does the same proxying (see frontend/nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
