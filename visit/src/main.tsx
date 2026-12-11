import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type HealthResponse = { ok: boolean };

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const apiBase = import.meta.env.VITE_API_BASE ?? "http://localhost:4000";
    fetch(`${apiBase}/api/health`)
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
