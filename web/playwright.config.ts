import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { baseURL: process.env.PULSE_WEB_URL ?? "http://127.0.0.1:8080", locale: "en-US" },
});
