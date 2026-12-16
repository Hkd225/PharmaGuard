import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Vite dev server proxies backend routes to FastAPI (dev only).
const BACKEND = "http://127.0.0.1:8000";

export default defineConfig(({ command }) => ({
  // Production build is served by FastAPI under /app, so assets must use /app/.
  base: command === "build" ? "/app/" : "/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    proxy: {
      "/investigments": BACKEND,
      "/documents": BACKEND,
      "/evidence": BACKEND,
      "/health": BACKEND,
      "/api": BACKEND,
    },
  },
  build: { outDir: "dist", sourcemap: false },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/tests/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
}));
