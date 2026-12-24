// Starts the page: tabs, status bar and the public example.

import { $ } from "./dom.js";
import { EXAMPLE_GENERIC, EXAMPLE_PRIMITIVE } from "./examples.js";
import { loadFiles, showPublicGeneric } from "./generic.js";
import { openGuide } from "./guide.js";
import { showPublicPrimitive } from "./primitive.js";
import { checkStatus, state, togglePower, whenPublic } from "./status.js";

const TABS = {
  "#primitive": {
    title: "Give an agent a task",
    subtitle: "The model chooses the tools. Python checks and runs them.",
  },
  "#generic": {
    title: "Let an agent work with files",
    subtitle: "Built-in tool calling, memory, skills, and commands that need your approval.",
  },
};

function showTab() {
  const hash = location.hash in TABS ? location.hash : "#primitive";
  $("title").textContent = TABS[hash].title;
  $("subtitle").textContent = TABS[hash].subtitle;
  $("primitive-panel").hidden = hash !== "#primitive";
  $("generic-panel").hidden = hash !== "#generic";
  for (const notes of document.querySelectorAll(".notes")) notes.hidden = notes.dataset.tab !== hash;
  for (const link of document.querySelectorAll(".tabs a")) {
    if (link.hash === hash) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (hash === "#generic" && !state.busy) loadFiles();
  if (location.hash === "#run") openGuide();
}

whenPublic(() => {
  if (state.isPublic) return;
  state.isPublic = true;
  $("llm").hidden = true;
  $("public").hidden = false;
  showPublicPrimitive(EXAMPLE_PRIMITIVE);
  showPublicGeneric(EXAMPLE_GENERIC);
});

window.addEventListener("hashchange", showTab);
$("power").addEventListener("click", togglePower);
// Notice when Ollama is started or stopped somewhere else.
window.addEventListener("focus", () => state.busy || state.switching || state.isPublic || checkStatus());
showTab();
checkStatus();
