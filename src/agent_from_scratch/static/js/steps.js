// Shared by both agents: runs one and shows its steps as soon as they happen.

import { $, show, startTimer, streamJson } from "./dom.js";
import { checkStatus, isBlocked, state, updateButtons } from "./status.js";

const WHO = {
  context: "Python",
  model: "Model",
  approval: "You",
  tool: "Tool",
  rejected: "Check",
  failed: "Stopped",
};

export class RunView {
  constructor(panel) {
    this.panel = panel;
    this.section = panel.querySelector(".run");
    this.steps = panel.querySelector(".steps");
    this.results = panel.querySelector(".results");
  }

  clear() {
    this.steps.replaceChildren();
    this.results.replaceChildren();
  }

  addStep(event) {
    this.section.hidden = false;
    const item = $("step-template").content.cloneNode(true).querySelector("li");
    item.className = event.type;
    item.querySelector(".who").textContent = WHO[event.type];
    item.querySelector(".step-title").textContent = event.title;
    item.querySelector(".step-time").textContent = `${event.at.toFixed(1)}s`;
    item.querySelector(".step-text").textContent = event.text;
    this.steps.append(item);
    return item;
  }

  addResult(title, text) {
    const card = $("result-template").content.cloneNode(true).querySelector("article");
    card.querySelector("h3").textContent = title;
    card.querySelector(".text").textContent = text;
    this.results.append(card);
    return card;
  }

  // Sends the form, and calls onEvent for every line that the agent reports.
  async run(path, body, onEvent) {
    if (isBlocked()) return;
    const message = this.panel.querySelector(".error");
    if (body.request.length < 3) {
      show(message, "Tell the agent what to do.");
      this.panel.querySelector("input").focus();
      return;
    }
    state.busy = true;
    updateButtons();
    show(message, "");
    this.clear();
    const stopTimer = startTimer(this.panel.querySelector(".progress"), "The agent is working");
    let ended = false;
    try {
      await streamJson(path, body, (event) => {
        onEvent(event);
        ended = event.type === "answer" || event.type === "failed";
      });
      if (!ended) throw new Error("The agent stopped early. Check that the app is running.");
    } catch (error) {
      show(message, error.message);
    } finally {
      stopTimer();
      state.busy = false;
      await checkStatus();
    }
  }
}

// The "Try" buttons fill in the request.
for (const button of document.querySelectorAll(".examples button")) {
  const input = button.closest("form").querySelector("input");
  button.addEventListener("click", () => (input.value = button.textContent));
}
