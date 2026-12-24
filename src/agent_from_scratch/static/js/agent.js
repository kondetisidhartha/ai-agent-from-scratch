// Primitive agent tab. Shows each step of the loop as soon as it happens.

import { $, show, startTimer, streamJson } from "./dom.js";
import { checkStatus, isBlocked, state, updateButtons } from "./status.js";

const WHO = { model: "Model", tool: "Tool", rejected: "Check", failed: "Stopped" };

function addStep(event) {
  const item = $("step-template").content.cloneNode(true).querySelector("li");
  item.className = event.type;
  item.querySelector(".who").textContent = WHO[event.type];
  item.querySelector(".step-title").textContent = event.title;
  item.querySelector(".step-time").textContent = `${event.at.toFixed(1)}s`;
  item.querySelector(".step-text").textContent = event.text;
  $("steps").append(item);
}

function addResult(title, text) {
  const card = $("result-template").content.cloneNode(true).querySelector("article");
  card.querySelector("h3").textContent = title;
  card.querySelector(".text").textContent = text;
  $("results").append(card);
  return card;
}

function addFile(name) {
  const text = addResult("PDF", "").querySelector(".text");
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

export function showEvent(event) {
  $("agent-run").hidden = false;
  if (event.type === "answer") {
    addResult("Answer", event.text);
    // The summaries come from Python, so they are complete even if the answer is not.
    for (const summary of event.summaries) addResult("Summary", summary);
  } else addStep(event);
  event.files.forEach(addFile);
}

export function showPublicAgent({ request, text, events }) {
  $("agent-form").hidden = true;
  $("run-heading").textContent = `Example: “${request}”`;
  show($("example-text"), `The text was about ${text}.`);
  events.forEach(showEvent);
}

async function run(event) {
  event.preventDefault();
  if (isBlocked()) return;
  const request = $("request").value.trim();
  if (request.length < 3) {
    show($("agent-message"), "Tell the agent what to do.");
    $("request").focus();
    return;
  }
  state.busy = true;
  updateButtons();
  show($("agent-message"), "");
  $("steps").replaceChildren();
  $("results").replaceChildren();
  const stopTimer = startTimer($("agent-progress"), "The agent is working");
  let ended = false;
  try {
    await streamJson("/api/primitive-agent", { request, text: $("text").value }, (item) => {
      showEvent(item);
      ended = item.type === "answer" || item.type === "failed";
    });
    if (!ended) throw new Error("The agent stopped early. Check that the app is running.");
  } catch (error) {
    show($("agent-message"), error.message);
  } finally {
    stopTimer();
    state.busy = false;
    await checkStatus();
  }
}

for (const button of document.querySelectorAll(".examples button")) {
  button.addEventListener("click", () => ($("request").value = button.textContent));
}
$("agent-form").addEventListener("submit", run);
