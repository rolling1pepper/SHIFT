import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

// The data files are the aggregates written by `python -m pipeline export`. They are never copied into the repository.
// Our own static files (static/og.png) are added to the build as they are.
export default defineConfig({
  base: "./",
  publicDir: process.env.SHIFT_WEB_DATA ?? "../derived/web",
  plugins: [{
    name: "shift-static",
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "og.png", source: readFileSync(new URL("static/og.png", import.meta.url)) });
    },
  }],
});
