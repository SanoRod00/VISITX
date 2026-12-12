// visit.html?code=DEMO1[&format=sign|captions|text]: a visitor page on its
// own, until the visit app's /join route replaces it. Without a valid code
// it asks for one. ?format=audio goes to the audio guide's own page.
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { cleanJoinCode } from "../engine/index.ts";
import { VisitorView, isFormat } from "./VisitorView.tsx";
import "./visitor.css";

function validCode(value: string | null): string {
  try {
    return value ? cleanJoinCode(value) : "";
  } catch {
    return "";
  }
}

const params = new URLSearchParams(location.search);
const askedFormat = params.get("format");

function VisitorPage() {
  const [code, setCode] = useState(() => validCode(params.get("code")));
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");

  if (code) return <VisitorView joinCode={code} initialFormat={isFormat(askedFormat) ? askedFormat : null} />;

  return (
    <main className="vx-visit">
      <h1>VisitX</h1>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const clean = validCode(typed);
          if (!clean) {
            setProblem("A join code is 4 to 12 letters or digits.");
            return;
          }
          history.replaceState(null, "", `?code=${clean}`);
          setCode(clean);
        }}
      >
        <p>
          <label htmlFor="vx-code">Join code from your guide</label>
        </p>
        <p>
          <input
            id="vx-code"
            className="vx-visit-input"
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            autoComplete="off"
            autoCapitalize="characters"
            aria-describedby="vx-code-problem"
          />
        </p>
        <p id="vx-code-problem" role="alert">{problem}</p>
        <button type="submit">Join the tour</button>
      </form>
    </main>
  );
}

if (askedFormat === "audio") {
  const code = validCode(params.get("code"));
  location.replace(code ? `/audio.html?code=${code}` : "/audio.html");
} else {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <VisitorPage />
    </StrictMode>,
  );
}
