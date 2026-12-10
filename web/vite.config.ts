import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Relative asset paths, so the built page also works when it is not served from the site root.
  base: "./",
  server: {
    // During `npm run dev` the page runs on Vite's port; its API calls go to web_server.py.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
