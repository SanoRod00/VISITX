// audio.html?code=DEMO1: the audio guide on its own page, so a blind visitor
// can follow a tour before the format screens exist. Without a valid code
// it asks for one.
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { cleanJoinCode } from "../engine/index.ts";
import { AudioGuide } from "./AudioGuide.tsx";
import "./audio.css";

function validCode(value: string | null): string {
  try {
    return value ? cleanJoinCode(value) : "";
  } catch {
    return "";
  }
}

function AudioPage() {
  const [code, setCode] = useState(() => validCode(new URLSearchParams(location.search).get("code")));
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");

  if (code) return <AudioGuide joinCode={code} />;

  return (
    <main className="vx-audio">
      <h1>VisitX audio guide</h1>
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
            className="vx-audio-input"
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

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AudioPage />
  </StrictMode>,
);
