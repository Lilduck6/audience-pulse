/** Build, development server and test settings. */
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // The overview chunk is mostly the chart library: about 530 kB, 181 kB once compressed. It is
  // fetched after sign-in only. The limit keeps a warning for anything bigger.
  build: { chunkSizeWarningLimit: 560 },
  server: {
    // The browser sees one origin, as in production: the session cookie needs no exception.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    environment: "jsdom",
    setupFiles: ["src/test/setup.ts"],
  },
});
