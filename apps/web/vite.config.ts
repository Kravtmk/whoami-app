import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// В dev-режиме /api проксируется на локальный API (как nginx в проде).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: process.env.API_URL ?? "http://localhost:8000",
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
