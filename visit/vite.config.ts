import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa"; // [Sano] needs vite-plugin-pwa in package.json

// Merged: Teta's react() plus every block marked [Sano] (the /api and
// /media proxy, the pages audio.html and visit.html, the service worker).
// docs/INTEGRATION.md.
export default defineConfig({
  // [Sano] Development: the cloud runs on https://localhost:8787 (cloud/dev.ps1);
  // proxy it so the visit site keeps one origin, as it has in production
  // (docs/SPEC.md, Hosting). Node does not read the mkcert root, so the
  // proxy does not check the local certificate.
  server: {
    proxy: {
      "/api": { target: "https://localhost:8787", secure: false },
      "/media": { target: "https://localhost:8787", secure: false },
    },
  },
  // [Sano] Three pages: the app (index.html), the audio guide on its own
  // (audio.html?code=DEMO1, src/audio/page.tsx) and the fallback visitor
  // page (visit.html?code=DEMO1&format=sign, src/visitor/page.tsx).
  build: {
    rollupOptions: {
      input: {
        // Relative to visit/, where npm run build runs.
        main: "index.html",
        audio: "audio.html",
        visit: "visit.html",
      },
    },
  },
  plugins: [
    react(),
    // [Sano] The service worker (offline media, fresh pages on every build).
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
        // A new build takes over at once: the new worker skips waiting,
        // claims open pages, and drops the old build's caches.
        skipWaiting: true,
        clientsClaim: true,
        cleanupOutdatedCaches: true,
        // Pages are never precached, so a phone never shows a stale build:
        // every navigation asks the network first and uses the last copy
        // only when offline. Hashed assets stay precached.
        globPatterns: ["**/*.{js,css,ico,png,svg}"],
        navigateFallback: null,
        runtimeCaching: [
          {
            urlPattern: ({ request, url }) =>
              request.mode === "navigate" &&
              !url.pathname.startsWith("/api/") &&
              !url.pathname.startsWith("/media/"),
            handler: "NetworkFirst",
            options: {
              cacheName: "visitx-pages",
              networkTimeoutSeconds: 5,
              expiration: { maxEntries: 20 },
            },
          },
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
          {
            // The Picture guide's photos (public/picture-guide/): cached the
            // first time a phone shows them, so the guide works offline after.
            urlPattern: ({ url }) =>
              url.pathname.startsWith("/picture-guide/") && url.pathname.endsWith(".jpg"),
            handler: "CacheFirst",
            options: {
              cacheName: "visitx-picture-guide",
              expiration: {
                maxEntries: 40,
                maxAgeSeconds: 60 * 60 * 24 * 30,
              },
            },
          },
        ],
      },
    }),
  ],
});
