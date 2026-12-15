import react from "@vitejs/plugin-react";
import { viteSingleFile } from "vite-plugin-singlefile";
import { defineConfig } from "vitest/config";

// MCP App views must be one self-contained HTML document, so the build inlines all scripts, styles, and images.
export default defineConfig({
  plugins: [react(), viteSingleFile()],
  build: { outDir: "dist" },
  test: { environment: "node", include: ["src/**/*.test.{ts,tsx}"] },
});
