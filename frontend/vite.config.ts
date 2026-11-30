import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 3000,
    strictPort: true,
    allowedHosts: [
      "qo0i54jvu0-3000.agent37.app",
      ".agent37.app",
      "pv-160c5d128225-a37l-f02849e9-17c5-4351-90ca-a9fbcf3b4b01.freebuff.site",
    ],
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
