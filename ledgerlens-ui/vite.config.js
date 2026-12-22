import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const proxy = {
  "/api": {
    target: "http://127.0.0.1:8765",
    changeOrigin: true,
  },
  "/docs": {
    target: "http://127.0.0.1:8765",
    changeOrigin: true,
  },
  "/openapi.json": {
    target: "http://127.0.0.1:8765",
    changeOrigin: true,
  },
};

export default defineConfig({
  plugins: [react()],

  css: {
    postcss: {
      plugins: [],
    },
  },

  server: {
    host: "127.0.0.1",
    port: 5178,
    strictPort: true,
    proxy,
  },

  preview: {
    host: "127.0.0.1",
    port: 5178,
    strictPort: true,
    proxy,
  },
});