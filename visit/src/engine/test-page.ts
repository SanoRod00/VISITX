// Drives engine-test.html: join by code, then show "Stop N: title".
// Everything is written with textContent; nothing from the cloud is markup.
import { followTour, type Following, type Snapshot } from "./index.ts";

const form = document.getElementById("join") as HTMLFormElement;
const input = document.getElementById("code") as HTMLInputElement;
const stopLine = document.getElementById("stop") as HTMLParagraphElement;
const statusLine = document.getElementById("status") as HTMLParagraphElement;

const code = new URLSearchParams(location.search).get("code");
if (code) input.value = code;

let following: Following | null = null;

function show(snapshot: Snapshot) {
  let line: string;
  if (snapshot.error) line = snapshot.error;
  else if (!snapshot.tour) line = "Loading the tour...";
  else if (snapshot.stop) line = `Stop ${snapshot.position}: ${snapshot.stop.title}`;
  else line = `${snapshot.tour.tour.title}: waiting for the guide to start.`;
  if (snapshot.ended) line += " (The tour has ended.)";
  // Only touch the live region when the words change, so a screen reader
  // hears each stop once.
  if (stopLine.textContent !== line) stopLine.textContent = line;
  statusLine.textContent = `Link: ${snapshot.status}`;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  following?.leave();
  try {
    following = followTour(input.value, show);
  } catch (error) {
    stopLine.textContent = error instanceof Error ? error.message : "That code cannot be used.";
  }
});
