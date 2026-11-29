import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.T2C_WEB_PORT || 5173),
    proxy: { "/api": process.env.T2C_API_TARGET || "http://127.0.0.1:8000" },
  },
});
