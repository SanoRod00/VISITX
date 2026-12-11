import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type HealthResponse = { ok: boolean };

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Same origin by default: the cloud serves this site and /api/ together
    // (docs/SPEC.md, Hosting), and `npm run dev` proxies /api to it. Set
    // VITE_API_BASE (an origin, no path) only to reach a cloud elsewhere.
    const apiBase = import.meta.env.VITE_API_BASE ?? "";
    fetch(`${apiBase}/api/v1/health`)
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
