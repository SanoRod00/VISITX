import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  // Development: the cloud runs on https://localhost:8787 (cloud/dev.ps1);
  // proxy it so the visit site keeps one origin, as it has in production
  // (docs/SPEC.md, Hosting). Node does not read the mkcert root, so the
  // proxy does not check the local certificate.
  server: {
    proxy: {
      "/api": { target: "https://localhost:8787", secure: false },
      "/media": { target: "https://localhost:8787", secure: false },
    },
  },
  // Two pages: the app (index.html) and the audio guide on its own
  // (audio.html?code=DEMO1, src/audio/page.tsx).
  build: {
    rollupOptions: {
      input: {
        // Relative to visit/, where npm run build runs.
        main: "index.html",
        audio: "audio.html",
      },
    },
  },
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "VisitX",
        short_name: "VisitX",
        description: "Accessible tourism for every visitor.",
        display: "standalone",
        start_url: "/",
        background_color: "#ffffff",
        theme_color: "#12355b",
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,ico,png,svg}"],
        // Navigations fall back to the app's index.html, except the audio
        // guide's own page and the cloud's routes.
        navigateFallbackDenylist: [/^\/audio\.html/, /^\/api\//, /^\/media\//],
        runtimeCaching: [
          {
            urlPattern: ({ url }) => url.pathname.startsWith("/media/"),
            handler: "CacheFirst",
            options: {
              cacheName: "visitx-media",
              expiration: {
                maxEntries: 100,
                maxAgeSeconds: 60 * 60 * 24 * 30,
              },
            },
          },
        ],
      },
    }),
  ],
});
