import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
  build: { chunkSizeWarningLimit: 900 },
  test: { env: { VITE_API_URL: "http://localhost:8000" }, environment: "jsdom", globals: true, setupFiles: "./src/test-setup.js" },
});
