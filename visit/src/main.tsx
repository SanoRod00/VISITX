import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { DEFAULT_API, TUNNEL_HEADERS } from "./engine/index.ts";
import "./styles.css";

type HealthResponse = { ok: boolean };

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // The engine's API base and headers: same origin by default (the cloud
    // serves this site and /api/ together, docs/SPEC.md, Hosting), and the
    // header that keeps a free ngrok tunnel from answering with its warning
    // page. VITE_VISITX_API reaches a cloud elsewhere.
    fetch(`${DEFAULT_API}/health`, { headers: TUNNEL_HEADERS, cache: "no-store", credentials: "omit" })
      .then(async (response) => {
        if (!response.ok) throw new Error(`Health check failed (${response.status})`);
        return (await response.json()) as HealthResponse;
      })
      .then(setHealth)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Health check failed"));
  }, []);

  return (
    <main>
      <h1>VisitX</h1>
      <p>Accessible tourism for every visitor.</p>
      <p aria-live="polite">
        {health ? `Cloud API health: ${health.ok ? "ok" : "unavailable"}` : error ? `Cloud API health: ${error}` : "Checking cloud API…"}
      </p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
