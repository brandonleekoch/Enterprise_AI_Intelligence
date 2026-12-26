import { defineConfig } from "vite";
export default defineConfig({
  build: {
    rolldownOptions: {
      onwarn(warning, warn) {
        // This entry point is already entirely client-side.
        if (warning.code === "MODULE_LEVEL_DIRECTIVE" &&
          warning.message.includes("lucide-react/") && warning.message.includes("use client")) return;
        warn(warning);
      },
    },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: "http://127.0.0.1:8031", changeOrigin: false },
      "/ready": "http://127.0.0.1:8031",
    },
  },
});
