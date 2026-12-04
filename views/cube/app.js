import { showComparison } from "./comparison.js";
import { CubeScene } from "./cube-scene.js";
import { expandTurns, FACE_ORDER, invertMoves } from "./notation.js";
import { VIEW_CONFIG } from "./view-config.js";

const bridge = window.AstrBotPluginView;
const endpoint = "cube/game";
const playButtons = ".solve-button, .game-actions button:not(#algorithm-toggle), [data-formula]";
const board = document.querySelector("#board");
const clock = document.querySelector("#time");
const moveCount = document.querySelector("#moves");
const status = document.querySelector("#game-status");
const PLAYING_STATUS = "playing";
const operation = document.querySelector("#operation");
const error = document.querySelector("#error");
const retry = document.querySelector("#retry");
const solveFeedback = document.querySelector("#solve-feedback");
const comparison = document.querySelector("#solver-comparison");
const formulaList = document.querySelector("#formulas");
const formulaField = document.querySelector("#formula-field");
const formulaToggle = document.querySelector("#formula-toggle");
const algorithmToggle = document.querySelector("#algorithm-toggle");
const algorithmField = document.querySelector("#algorithm-field");
const algorithmList = document.querySelector("#algorithms");
const noAlgorithms = document.querySelector("#no-algorithms");
const compareAction = document.querySelector("#compare-action");
const sidePanels = [[formulaToggle, formulaField], [algorithmToggle, algorithmField]];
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
let solveError = false;
let busy = false;
let solving = "";
let animatingSolution = null;
const turnQueue = [];
const turnSequence = [];
let activeOperation = "";
let recording = null;
let turnTimer = 0;
let renderedFormulas = "";
let renderedAlgorithms = "";
let scene;
try {
  scene = new CubeScene(
    board, (turn) => perform("turn", turn, true), () => state && !busy && !turnQueue.length,
    updateOrientation, (turn) => {
      const relativeFace = FACE_ORDER[(recording?.orientation ?? scene.orientation).indexOf(turn[0])];
      activeOperation = relativeFace + turn.slice(1).replace("'", "′");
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
      if (!state || !scene?.orientation || scene.draggingLayer || solving) return;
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
    : activeOperation || manual || (!busy && !errorKey ? state?.solution?.notation ?? "" : "");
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
    (state?.status === PLAYING_STATUS ? Math.floor(performance.now() - receivedAt) : 0);
  clock.textContent = formatTime(elapsed);
}

function updateInterface() {
  const moves = state?.move_count ?? 0;
  moveCount.textContent = localize(moves === 1 ? "moveCountOne" : "moveCount").replace("{count}", moves);
  status.textContent = localize(solving || (recording ? "recording" : state?.status ?? "loading"));
  const showSolveError = Boolean(errorKey && solveError);
  const solution = animatingSolution ?? (busy ? null : state?.solution);
  error.hidden = !errorKey || showSolveError;
  error.textContent = error.hidden ? "" : localize(errorKey);
  retry.hidden = Boolean(state || busy || error.hidden);
  solveFeedback.classList.toggle("is-error", showSolveError);
  let feedback = showSolveError ? localize(errorKey) : "";
  if (solution && !recording && !turnQueue.length && !errorKey) {
    feedback = solution.stage
      ? localize("solveStages." + solution.stage).replace("{pieces}", solution.pieces.join(localize("pieceSeparator")))
      : localize("solveComplete")
        .replace("{algorithm}", localize("algorithms." + solution.algorithm))
        .replace("{turns}", solution.turns);
  }
  if (solveFeedback.textContent !== feedback) {
    solveFeedback.textContent = feedback;
    solveFeedback.scrollTop = 0;
  }
  // Temporary input locks keep the buttons at their normal opacity.
  const ready = Boolean(scene && state);
  const actionBlocked = busy || turnQueue.length > 0;
  for (const button of document.querySelectorAll(`${playButtons}, #record-start`)) {
    const action = button.dataset.action;
    button.disabled = !ready || (action === "undo"
      ? !(recording ? recording.moves.length : state.can_undo)
      : Boolean(recording) || (button.matches(".solve-button") && state.is_solved)
        || (button === compareAction && !state.enabled_algorithms.length));
    button.setAttribute("aria-disabled", String(button.disabled || actionBlocked));
  }
  for (const { button } of faceButtons) {
    button.disabled = !ready;
    button.setAttribute("aria-disabled", String(!ready || Boolean(solving)));
  }
  for (const button of document.querySelectorAll(".toolbar button, #algorithm-toggle")) {
    button.disabled = !ready;
  }
  recordActions.hidden = !recording;
  recordCancel.disabled = !ready;
  recordCancel.setAttribute("aria-disabled", String(recordCancel.disabled || busy));
  recordConfirm.disabled = !ready || !recording?.moves.length;
  recordConfirm.setAttribute("aria-disabled", String(recordConfirm.disabled || actionBlocked));
}

function renderGame() {
  scene?.setState(state.faces, state.colors);
  updateOrientation();
  renderFormulas();
  const algorithmSignature = state.enabled_algorithms.join(" ");
  if (algorithmSignature !== renderedAlgorithms) {
    const buttons = state.enabled_algorithms.map((name) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "solve-button";
      button.dataset.action = "solve";
      button.dataset.algorithm = name;
      button.dataset.i18n = "algorithms." + name;
      button.textContent = localize(button.dataset.i18n);
      return button;
    });
    algorithmList.replaceChildren(...buttons, noAlgorithms, compareAction);
    renderedAlgorithms = algorithmSignature;
  }
  noAlgorithms.hidden = Boolean(state.enabled_algorithms.length);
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
  solving = { compare: "comparing", solve_step: "solving", solve: "solving" }[action] ?? "";
  errorKey = "";
  updateInterface();
  try {
    if (recording) {
      if (action === "undo") {
        const { moves } = recording.moves.pop();
        updateOperation();
        await scene.animate(invertMoves(moves), { isPreview: true });
      } else {
        const moves = expandTurns(notation).join("");
        recording.moves.push({ moves, symbol: symbol || activeOperation });
        activeOperation = "";
        updateOperation();
        if (!alreadyAnimated) await scene.animate(moves, { isPreview: true });
      }
      return;
    }
    let body = { action, notation, revision: state?.revision };
    if (action === "solve" && notation) {
      body = { ...body, notation: "", algorithm: notation };
    }
    if (action === "formula") {
      const orientation = scene.orientation;
      const formula = state.formulas[notation];
      activeOperation = expandTurns(formula).map((turn) => {
        const face = turn[0].toUpperCase();
        return face + (turn.length === 2 ? "2" : turn === face ? "" : "′");
      }).join(" ");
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
      : await bridge.apiPost(endpoint, body);
    if (action === "compare") {
      showComparison(comparison, next.results, localize);
      return;
    }
    if (next.solution) {
      animatingSolution = next.solution;
      activeOperation = next.solution.notation;
      updateOperation();
      updateInterface();
    }
    if (scene && state && next.moves && !alreadyAnimated) {
      const moves = action === "undo" ? invertMoves(next.moves) : next.moves;
      const responseTime = performance.now();
      if (next.status === PLAYING_STATUS && state.status !== PLAYING_STATUS) {
        state.status = next.status;
        state.elapsed_ms = next.elapsed_ms;
        receivedAt = responseTime;
        updateClock();
        updateInterface();
      }
      await scene.animate(moves, {
        playbackNotation: next.solution?.notation ?? (action === "formula" ? body.notation : ""),
      });
      if (next.status === PLAYING_STATUS) next.elapsed_ms += Math.floor(performance.now() - responseTime);
    }
    state = next;
    receivedAt = performance.now();
    renderGame();
  } catch (caught) {
    if (alreadyAnimated) scene.setState(state.faces, state.colors);
    solveError = Boolean(solving);
    errorKey = {
      invalid_moves: "invalidMoves",
      cube_changed: "cubeChanged",
      cube_already_solved: "cubeAlreadySolved",
      solve_failed: "solveFailed",
      no_enabled_algorithms: "noEnabledAlgorithms",
      solve_algorithm_disabled: "solveAlgorithmDisabled",
      solve_timed_out: "searchTimedOut",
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
    solving = "";
    animatingSolution = null;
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
  if (formulaField.dataset.open === "true") formulaToggle.click();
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
  if (recordConfirm.getAttribute("aria-disabled") === "true" || scene.draggingLayer) return;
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
    if (formulaField.dataset.open !== "true") formulaToggle.click();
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

document.querySelector("main").addEventListener("click", ({ target }) => {
  const button = target.closest(playButtons);
  if (!button || button.disabled || button.getAttribute("aria-disabled") === "true") return;
  if (button.hasAttribute("data-formula")) {
    perform("formula", button.dataset.formula);
    return;
  }
  perform(button.dataset.action, button.dataset.algorithm);
});

const smartView = document.querySelector("#smart-view");
const autoOrbit = document.querySelector("#auto-orbit");
smartView.addEventListener("click", () => {
  const enabled = smartView.getAttribute("aria-pressed") === "false";
  if (enabled && autoOrbit.getAttribute("aria-pressed") === "true") autoOrbit.click();
  scene.setSmartView(enabled);
  smartView.setAttribute("aria-pressed", String(enabled));
});

autoOrbit.addEventListener("click", () => {
  const enabled = autoOrbit.getAttribute("aria-pressed") === "false";
  if (enabled && smartView.getAttribute("aria-pressed") === "true") smartView.click();
  scene.setAutoOrbit(enabled);
  autoOrbit.setAttribute("aria-pressed", String(enabled));
});

document.querySelector("#reset-view").addEventListener("click", () => {
  scene.setAutoOrbit(false);
  autoOrbit.setAttribute("aria-pressed", "false");
  scene.resetView();
});

retry.addEventListener("click", () => perform("state"));

for (const [toggle, panel] of sidePanels) {
  toggle.addEventListener("click", () => {
    const open = panel.dataset.open === "false";
    for (const [otherToggle, otherPanel] of sidePanels) {
      const expanded = open && otherPanel === panel;
      otherPanel.dataset.open = String(expanded);
      otherToggle.setAttribute("aria-expanded", String(expanded));
    }
  });
}
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || formulaDialog.open || comparison.open) return;
  const activePanel = sidePanels.find(([, panel]) => panel.dataset.open === "true");
  activePanel?.[0].click();
  activePanel?.[0].focus();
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
  for (const { button, face, label } of faceButtons) {
    button.title = localize(label).replace("{face}", localize("faces." + face));
    button.setAttribute("aria-label", button.title);
  }
  updateOrientation();
  updateInterface();
});

bridge.ready().then(() => perform("state"));
setInterval(updateClock, 50);
