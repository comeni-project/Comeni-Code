/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// M0 part 5 spec, P5.2–P5.3; the /api proxy is part 7's (P7.2); /_allauth is M4.3's (M4A.3),
// where allauth serves sign-in, sign-up and GitHub's callback. ops/nginx/app.conf matches.
// Where the Django API listens; Compose sets this to its api service (part 8).
const apiOrigin = process.env.CODE_WEB_API_ORIGIN ?? "http://127.0.0.1:8000";
const proxy = {
  "/api": { target: apiOrigin },
  "/_allauth": { target: apiOrigin },
};

// The release the page says it is (index.html); its image sets it.
process.env.VITE_CODE_RELEASE ??= "0";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // What is in the bundle and under which licence; `npm run notices` makes the page of it.
  build: { license: { fileName: "licenses.json" } },
  server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test-setup.ts"],
  },
});
