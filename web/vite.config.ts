import { defineConfig } from "vite";

// The data files are the aggregates written by `python -m pipeline export`. They are never copied into the repository.
export default defineConfig({
  base: "./",
  publicDir: process.env.SHIFT_WEB_DATA ?? "../derived/web",
});
