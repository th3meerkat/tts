import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const DEV_PORT = 5173;
const API_TARGET = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: DEV_PORT,
    proxy: { "/api": API_TARGET },
  },
  build: { outDir: "dist" },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
  },
});
