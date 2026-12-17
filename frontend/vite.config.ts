import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dev: /api được proxy sang FastAPI (uvicorn, cổng 8000) để không cần CORS.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  return {
    plugins: [react()],
    server: {
      fs: { allow: [".", "../backend/app/result/risk_names.json"] },
      proxy: { "/api": env.VITE_API_PROXY_TARGET || "http://localhost:8000" },
    },
    test: { environment: "node" },
  };
});
