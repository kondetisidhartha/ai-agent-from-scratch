// Starts the page, and switches between the app and the public example.

import { showPublicAgent } from "./agent.js";
import { $ } from "./dom.js";
import { EXAMPLE_RUN } from "./examples.js";
import { openGuide } from "./guide.js";
import { checkStatus, state, togglePower, whenPublic } from "./status.js";

whenPublic(() => {
  if (state.isPublic) return;
  state.isPublic = true;
  $("llm").hidden = true;
  $("public").hidden = false;
  showPublicAgent(EXAMPLE_RUN);
});

$("power").addEventListener("click", togglePower);
// Ollama may be started or stopped in a terminal in the meantime.
window.addEventListener("focus", () => !state.busy && !state.switching && !state.isPublic && checkStatus());
if (location.hash === "#run") openGuide();
checkStatus();
