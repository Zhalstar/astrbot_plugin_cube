import { CubeScene, FACE_ORDER } from "./cube-scene.js";
import { VIEW_CONFIG } from "./view-config.js";

const bridge = window.AstrBotPluginView;
const endpoint = "cube/game";
const board = document.querySelector("#board");
const clock = document.querySelector("#time");
const status = document.querySelector("#game-status");
const operation = document.querySelector("#operation");
const error = document.querySelector("#error");
const retry = document.querySelector("#retry");
const aiExplanation = document.querySelector("#ai-explanation");
const aiButtons = document.querySelectorAll(".ai-button");
const formulaList = document.querySelector("#formulas");
const formulaField = document.querySelector("#formula-field");
const formulaToggle = document.querySelector("#formula-toggle");
const confirmDialog = document.querySelector("#game-confirm");
const recordStart = document.querySelector("#record-start");
const recordActions = document.querySelector("#record-actions");
const recordCancel = document.querySelector("#record-cancel");
const recordConfirm = document.querySelector("#record-confirm");
const formulaDialog = document.querySelector("#formula-save");
const formulaName = document.querySelector("#formula-name");
const formulaSaveError = document.querySelector("#formula-save-error");
const currentFront = document.querySelector("#current-front");
const localize = (key) => bridge.t("views.cube." + key);

let state = null;
let receivedAt = 0;
let errorKey = "";
let errorFromAI = false;
let busy = false;
let aiPending = false;
let animatingAiResult = null;
const turnQueue = [];
const turnSequence = [];
let activeOperation = "";
let recording = null;
let turnTimer = 0;
let renderedFormulas = "";
let scene;
try {
  scene = new CubeScene(
    board, (turn) => perform("turn", turn, true), () => state && !busy && !turnQueue.length,
    updateOrientation, (face, quarters) => {
      const relativeFace = FACE_ORDER[(recording?.orientation ?? scene.orientation).indexOf(face)];
      const count = Math.abs(quarters);
      activeOperation = Array(Math.floor(count / 2)).fill(relativeFace + "2")
        .concat(count % 2 ? [relativeFace + (quarters < 0 ? "′" : "")] : []).join(" ");
      updateOperation();
    },
  );
} catch {
  board.hidden = true;
  document.querySelector("#graphics-error").hidden = false;
}
const faces = document.querySelector("#faces");
const faceButtons = [];

for (const [suffix, label] of [["", "clockwise"], ["'", "counterclockwise"]]) {
  for (const [index, face] of [...FACE_ORDER].entries()) {
    const button = document.createElement("button");
    button.type = "button";
    button.disabled = true;
    button.textContent = face + (suffix ? "′" : "");
    button.addEventListener("click", () => {
      if (!state || !scene?.orientation || scene.draggingLayer) return;
      const notation = (recording?.orientation ?? scene.orientation)[index] + suffix;
      const now = performance.now();
      const previous = turnQueue.at(-1);
      if (previous?.notation === notation && now < previous.readyAt) {
        previous.notation = notation[0] + "2";
        previous.symbol = face + "2";
        previous.readyAt = now;
      } else {
        turnQueue.push({ notation, symbol: button.textContent, readyAt: now + VIEW_CONFIG.doubleTapWindowMs });
      }
      updateOperation();
      updateInterface();
      playQueuedTurns();
    });
    faces.append(button);
    faceButtons.push({ button, index, face, label });
  }
}

function updateOperation() {
  const queued = turnQueue.map(({ symbol }) => symbol);
  const manual = [...turnSequence, ...queued].join(" ");
  const text = recording
    ? [...recording.moves.map(({ symbol }) => symbol), activeOperation, ...queued].filter(Boolean).join(" ")
    : activeOperation || manual || (!busy && !errorKey ? state?.ai_notation ?? "" : "");
  if (operation.textContent !== text) {
    operation.textContent = text;
    operation.scrollLeft = recording || (!activeOperation && manual) ? operation.scrollWidth : 0;
  }
}

function playQueuedTurns() {
  clearTimeout(turnTimer);
  if (busy || !turnQueue.length) return;
  const delay = turnQueue[0].readyAt - performance.now();
  if (turnQueue.length === 1 && delay > 0) {
    turnTimer = setTimeout(playQueuedTurns, delay);
    return;
  }
  const { notation, symbol } = turnQueue.shift();
  if (!recording) turnSequence.push(symbol);
  perform("turn", notation, false, symbol);
}

function updateOrientation() {
  if (!state || !scene?.orientation) return;
  const orientation = recording?.orientation ?? scene.orientation;
  const front = orientation[0];
  const color = state.colors[FACE_ORDER.indexOf(front)];
  const colorName = bridge.t("views.cube.faceColors." + color, localize("faceColors." + front));
  currentFront.setAttribute("aria-label", `${localize("currentFront")} ${colorName}`);
  currentFront.style.setProperty("--face-color", color);
  currentFront.hidden = false;
  for (const { button, index } of faceButtons) {
    button.style.setProperty("--face-color", state.colors[FACE_ORDER.indexOf(orientation[index])]);
  }
}

function formatTime(ms) {
  const minutes = String(Math.floor(ms / 60000)).padStart(2, "0");
  const seconds = String(Math.floor(ms / 1000) % 60).padStart(2, "0");
  return minutes + ":" + seconds + "." + String(ms % 1000).padStart(3, "0");
}

function updateClock() {
  const elapsed = (state?.elapsed_ms ?? 0) +
    (state?.status === "playing" ? Math.floor(performance.now() - receivedAt) : 0);
  clock.textContent = formatTime(elapsed);
}

function updateInterface() {
  status.textContent = localize(aiPending ? "aiThinking" : recording ? "recording" : state?.status ?? "loading");
  const showAiError = Boolean(errorKey && errorFromAI);
  const aiResult = animatingAiResult ?? (busy ? null : state);
  const showAiExplanation = !recording && !turnQueue.length && !errorKey && aiResult?.ai_notation;
  error.hidden = !errorKey || showAiError;
  error.textContent = error.hidden ? "" : localize(errorKey);
  retry.hidden = Boolean(state || busy || error.hidden);
  aiExplanation.classList.toggle("is-error", showAiError);
  const explanation = showAiError
    ? localize(errorKey)
    : showAiExplanation ? aiResult.ai_explanation || localize("aiSolveFallback") : "";
  if (aiExplanation.textContent !== explanation) {
    aiExplanation.textContent = explanation;
    aiExplanation.scrollTop = 0;
  }
  for (const button of document.querySelectorAll("main button:not(#retry)")) {
    button.disabled = !scene || !state || (button.dataset.action === "undo" && !(recording ? recording.moves.length : state.can_undo));
  }
  const aiBlocked = busy || turnQueue.length > 0;
  for (const button of aiButtons) {
    button.disabled ||= Boolean(recording) || state?.is_solved === true;
    // Keep the icons steady while a queued turn or animation blocks activation.
    button.setAttribute("aria-disabled", String(button.disabled || aiBlocked));
  }
  if (aiPending) {
    for (const button of document.querySelectorAll("#faces button, .game-actions button, [data-formula]")) {
      button.disabled = true;
    }
  }
  recordActions.hidden = !recording;
  recordCancel.disabled = busy;
  recordConfirm.disabled = !recording?.moves.length || busy || Boolean(turnQueue.length);
  recordStart.disabled = !scene || !state || aiPending || Boolean(recording);
  for (const button of document.querySelectorAll('[data-formula], [data-action="reset"], [data-action="scramble"]')) {
    button.disabled ||= Boolean(recording);
  }
}

function renderGame() {
  scene?.setState(state.faces, state.colors);
  updateOrientation();
  document.querySelector("#moves").textContent = state.move_count;
  renderFormulas();
  updateClock();
}

function renderFormulas() {
  const formulaSignature = JSON.stringify(state.formulas);
  if (formulaSignature !== renderedFormulas) {
    const buttons = Object.entries(state.formulas).map(([name, moves]) => {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.formula = name;
      button.title = moves;
      button.textContent = bridge.t("views.cube.formulaNames." + name, name);
      button.addEventListener("click", () => perform("formula", name));
      return button;
    });
    formulaList.replaceChildren(...buttons, recordStart);
    formulaField.hidden = false;
    formulaToggle.hidden = false;
    renderedFormulas = formulaSignature;
  }
}

async function perform(action, notation = "", alreadyAnimated = false, symbol = "") {
  if (busy || scene?.draggingLayer || ((!scene || !state) && action !== "state")) return;
  if (turnQueue.length && action !== "turn") return;
  if (recording && (action !== "undo" && action !== "turn")) return;
  busy = true;
  aiPending = action === "ai_turn" || action === "ai_solve";
  errorKey = "";
  updateInterface();
  try {
    if (recording) {
      if (action === "undo") {
        const { moves } = recording.moves.pop();
        updateOperation();
        const inverse = [...moves].reverse().map((move) => move === move.toUpperCase() ? move.toLowerCase() : move.toUpperCase()).join("");
        await scene.animate(inverse, false, true);
      } else {
        const moves = [...notation.matchAll(/([FBLRUD])(2)?(')?/g)]
          .map(([, face, twice, prime]) => (prime ? face.toLowerCase() : face).repeat(twice ? 2 : 1)).join("");
        recording.moves.push({ moves, symbol: symbol || activeOperation });
        activeOperation = "";
        updateOperation();
        if (!alreadyAnimated) await scene.animate(moves, false, true);
      }
      return;
    }
    let body = { action, revision: state?.revision };
    if (aiPending) {
      body.locale = bridge.getLocale();
    } else {
      body.notation = notation;
    }
    if (action === "formula") {
      const orientation = scene.orientation;
      const formula = state.formulas[notation];
      activeOperation = (formula.replace(/\s+/g, "").match(/[FBLRUDfblrud]2?['′’]?/g) || [])
        .map(([face, ...suffix]) => face.toUpperCase() + (
          suffix.includes("2") ? "2" : suffix.length || face === face.toLowerCase() ? "′" : ""
        )).join(" ");
      const moves = formula.replace(/[FBLRUDfblrud]/g, (move) => {
        const face = move.toUpperCase();
        const mapped = orientation[FACE_ORDER.indexOf(face)];
        return move === face ? mapped : mapped.toLowerCase();
      });
      body = { ...body, action: "turn", notation: moves };
    } else if (action === "undo" || action === "reset" || action === "scramble") {
      activeOperation = { undo: "↶", reset: "⟲", scramble: "⇄" }[action];
    }
    updateOperation();
    const next = action === "state"
      ? await bridge.apiGet(endpoint)
      : await bridge.apiPost(aiPending ? `${endpoint}/ai` : endpoint, body);
    if (next.ai_notation) {
      animatingAiResult = next;
      activeOperation = next.ai_notation;
      updateOperation();
      updateInterface();
    }
    if (scene && state && next.moves && !alreadyAnimated) {
      const moves = action === "undo"
        ? Array.from(next.moves).reverse().map((move) =>
          move === move.toUpperCase() ? move.toLowerCase() : move.toUpperCase()).join("")
        : next.moves;
      const responseTime = performance.now();
      if (next.status === "playing" && state.status !== "playing") {
        state.status = next.status;
        state.elapsed_ms = next.elapsed_ms;
        receivedAt = responseTime;
        updateClock();
        updateInterface();
      }
      await scene.animate(moves, action === "formula", false, aiPending ? 30 : undefined);
      if (next.status === "playing") next.elapsed_ms += Math.floor(performance.now() - responseTime);
    }
    state = next;
    receivedAt = performance.now();
    renderGame();
  } catch (caught) {
    if (alreadyAnimated) scene.setState(state.faces, state.colors);
    errorFromAI = aiPending;
    errorKey = {
      invalid_moves: "invalidMoves",
      cube_changed: "cubeChanged",
      cube_already_solved: "cubeAlreadySolved",
      ai_solve_failed: "aiSolveFailed",
    }[caught.message] || "requestFailed";
    if (caught.message === "cube_changed" || caught.message === "cube_already_solved") {
      turnQueue.length = 0;
      try {
        state = await bridge.apiGet(endpoint);
        receivedAt = performance.now();
        renderGame();
      } catch {
        errorKey = "requestFailed";
      }
    }
  } finally {
    busy = false;
    aiPending = false;
    animatingAiResult = null;
    activeOperation = "";
    if (!turnQueue.length) turnSequence.length = 0;
    updateOperation();
    updateInterface();
    playQueuedTurns();
  }
}

recordStart.addEventListener("click", () => {
  if (busy || turnQueue.length || scene.draggingLayer || recording) return;
  recording = { orientation: scene.orientation, moves: [] };
  errorKey = "";
  formulaName.value = "";
  if (autoOrbit.getAttribute("aria-pressed") === "true") autoOrbit.click();
  if (formulaToggle.getClientRects().length && formulaField.dataset.open === "true") formulaToggle.click();
  updateOrientation();
  updateOperation();
  updateInterface();
  faces.querySelector("button").focus();
});

function finishRecording() {
  recording = null;
  updateOperation();
  scene.setState(state.faces, state.colors);
  updateOrientation();
  updateInterface();
}

recordCancel.addEventListener("click", () => {
  if (busy || scene.draggingLayer) return;
  turnQueue.length = 0;
  finishRecording();
  faces.querySelector("button").focus();
});
recordConfirm.addEventListener("click", () => {
  if (scene.draggingLayer) return;
  formulaSaveError.hidden = true;
  formulaDialog.showModal();
});
document.querySelector("#formula-save-back").addEventListener("click", () => formulaDialog.close());
document.querySelector("#formula-save-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy || !recording) return;
  const submit = document.querySelector("#formula-save-submit");
  const back = document.querySelector("#formula-save-back");
  submit.disabled = back.disabled = true;
  busy = true;
  formulaSaveError.hidden = true;
  try {
    const notation = recording.moves.map(({ symbol }) => symbol).join(" ").replaceAll("′", "'");
    const result = await bridge.apiPost("cube/formulas", { name: formulaName.value.trim(), notation });
    state.formulas = result.formulas;
    renderFormulas();
    finishRecording();
    formulaDialog.close();
    if (formulaToggle.getClientRects().length && formulaField.dataset.open !== "true") formulaToggle.click();
    formulaList.scrollTop = formulaList.scrollHeight;
    recordStart.focus();
  } catch (caught) {
    formulaSaveError.textContent = localize({
      formula_exists: "formulaExists", formula_save_failed: "formulaSaveFailed",
      invalid_formula_name: "invalidFormulaName", invalid_moves: "invalidMoves",
    }[caught.message] || "requestFailed");
    formulaSaveError.hidden = false;
  } finally {
    busy = false;
    submit.disabled = back.disabled = false;
    updateInterface();
  }
});
formulaDialog.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });

for (const button of aiButtons) {
  button.addEventListener("click", () => {
    if (button.getAttribute("aria-disabled") === "true") return;
    perform(button.dataset.action);
  });
}

for (const button of document.querySelectorAll(".game-actions button")) {
  button.addEventListener("click", () => {
    const { action } = button.dataset;
    if (action === "undo") {
      perform(action);
      return;
    }
    if (busy || turnQueue.length || scene.draggingLayer || confirmDialog.open) return;
    confirmDialog.dataset.action = action;
    confirmDialog.returnValue = "";
    document.querySelector("#confirm-title").textContent = localize("confirmTitle." + action);
    document.querySelector("#confirm-message").textContent = localize("confirmMessage." + action);
    document.querySelector("#confirm-action").textContent = localize(action);
    confirmDialog.showModal();
  });
}
confirmDialog.addEventListener("close", () => {
  if (confirmDialog.returnValue === "confirm") perform(confirmDialog.dataset.action);
});

const autoOrbit = document.querySelector("#auto-orbit");
autoOrbit.addEventListener("click", () => {
  const enabled = autoOrbit.getAttribute("aria-pressed") === "false";
  scene.setAutoOrbit(enabled);
  autoOrbit.setAttribute("aria-pressed", String(enabled));
});

document.querySelector("#reset-view").addEventListener("click", () => {
  scene.setAutoOrbit(false);
  autoOrbit.setAttribute("aria-pressed", "false");
  scene.resetView();
});

retry.addEventListener("click", () => perform("state"));

formulaToggle.addEventListener("click", () => {
  const open = formulaToggle.getAttribute("aria-expanded") === "false";
  formulaToggle.setAttribute("aria-expanded", String(open));
  formulaField.dataset.open = String(open);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !formulaDialog.open && !confirmDialog.open && formulaField.dataset.open === "true" && formulaToggle.getClientRects().length) {
    formulaToggle.click();
    formulaToggle.focus();
  }
});

bridge.onContext(({ locale, i18n }) => {
  document.documentElement.lang = i18n?.[locale] ? locale : "zh-CN";
  document.title = localize("title");
  document.querySelector("#cube-title img").alt = document.title;
  for (const item of document.querySelectorAll("[data-i18n]")) {
    item.textContent = localize(item.dataset.i18n);
  }
  for (const button of formulaList.querySelectorAll("[data-formula]")) {
    const name = button.dataset.formula;
    button.textContent = bridge.t("views.cube.formulaNames." + name, name);
  }
  for (const button of document.querySelectorAll(".icon-button")) {
    button.title = localize(button.dataset.label || button.dataset.action || "formula");
    button.setAttribute("aria-label", button.title);
  }
  board.title = localize("boardHelp");
  for (const { button, face, label } of faceButtons) {
    button.title = localize(label).replace("{face}", localize("faces." + face));
    button.setAttribute("aria-label", button.title);
  }
  updateOrientation();
  updateInterface();
});

bridge.ready().then(() => perform("state"));
setInterval(updateClock, 50);
