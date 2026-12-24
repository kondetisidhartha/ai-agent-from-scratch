// Primitive agent tab.

import { $, show } from "./dom.js";
import { state } from "./status.js";
import { RunView } from "./steps.js";

const view = new RunView($("primitive-panel"));

function addFile(name) {
  const text = view.addResult("PDF", "").querySelector(".text");
  if (state.isPublic) {
    text.textContent = name;
    return;
  }
  const link = document.createElement("a");
  link.href = `/api/files/${encodeURIComponent(name)}`;
  link.download = name;
  link.textContent = `Download ${name}`;
  text.append(link);
}

function showEvent(event) {
  if (event.type === "answer") {
    view.addResult("Answer", event.text);
    // The summaries come from Python, so they are complete even if the answer is not.
    for (const summary of event.summaries) view.addResult("Summary", summary);
  } else view.addStep(event);
  event.files.forEach(addFile);
}

export function showPublicPrimitive({ request, text, events }) {
  $("primitive-form").hidden = true;
  $("primitive-heading").textContent = `Example: “${request}”`;
  show($("example-text"), `The text was about ${text}.`);
  events.forEach(showEvent);
}

$("primitive-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const body = { request: $("request").value.trim(), text: $("text").value };
  view.run("/api/primitive-agent", body, showEvent);
});
