import { build, preview } from "vite";

// Keep rehearsal assets separate from the normal build and archived screenshots.
const config = process.features.typescript
  ? { ...(await import("../vite.config.ts")).default({ mode: "production", command: "build" }), configFile: false }
  : {};
const options = { ...config, build: { outDir: process.argv[3] } };
await build(options);
await preview({
  ...options,
  preview: {
    host: "127.0.0.1",
    port: Number(process.argv[2]),
    strictPort: true,
    proxy: { "/api": process.env.VITE_API_PROXY_TARGET },
  },
});
