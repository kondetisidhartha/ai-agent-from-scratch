// Generic agent tab: approvals for commands, and the files in the workspace.

import { $, request, sendJson, show } from "./dom.js";
import { state } from "./status.js";
import { RunView } from "./steps.js";

const view = new RunView($("generic-panel"));

function addApproval(event) {
  const item = view.addStep(event);
  if (state.isPublic) return;
  const buttons = $("approval-template").content.cloneNode(true).querySelector("div");
  item.append(buttons);
  const [allow, refuse] = buttons.querySelectorAll("button");
  const answer = async (isAllowed) => {
    allow.disabled = refuse.disabled = true;
    try {
      await sendJson(`/api/generic-agent/approvals/${event.approval_id}`, { allow: isAllowed });
      buttons.textContent = isAllowed ? "You allowed it." : "You refused it.";
    } catch (error) {
      buttons.textContent = error.message;
    }
  };
  allow.addEventListener("click", () => answer(true));
  refuse.addEventListener("click", () => answer(false));
  // The agent waits, so make sure the question is visible.
  item.scrollIntoView({ block: "center" });
}

function hideText(item) {
  const text = item.querySelector(".step-text");
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Show what the model gets";
  text.replaceWith(details);
  details.append(summary, text);
}

function showEvent(event) {
  if (event.type === "answer") view.addResult("Answer", event.text);
  else if (event.type === "approval") addApproval(event);
  else {
    const item = view.addStep(event);
    if (event.type === "context") hideText(item);
  }
  if (event.type === "answer" || event.type === "failed") {
    // Python compared the files before and after, so this does not depend on the answer.
    view.addResult("Changed files", event.changes.join("\n") || "None");
  }
}

function showFiles(files) {
  $("files").replaceChildren(
    ...files.map(({ path, text }) => {
      const item = $("file-template").content.cloneNode(true).querySelector("details");
      item.querySelector("summary").textContent = path;
      item.querySelector("code").textContent = text;
      return item;
    }),
  );
}

export async function loadFiles() {
  if (state.isPublic) return;
  try {
    showFiles(await request("/api/generic-agent/files"));
    show($("files-message"), "");
  } catch (error) {
    if (error.status !== 404) show($("files-message"), error.message);
  }
}

export function showPublicGeneric({ request: task, events, files }) {
  $("generic-form").hidden = true;
  $("generic-heading").textContent = `Example: “${task}”`;
  events.forEach(showEvent);
  showFiles(files);
}

$("generic-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  await view.run("/api/generic-agent", { request: $("task").value.trim() }, showEvent);
  await loadFiles();
});
