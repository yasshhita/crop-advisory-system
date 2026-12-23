import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the React server forwards /api calls to FastAPI.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://localhost:8000" } },
});
