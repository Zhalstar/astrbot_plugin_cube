import { CubeScene, FACE_ORDER } from "./cube-scene.js";

const bridge = window.AstrBotPluginView;
const endpoint = "cube/game";
const board = document.querySelector("#board");
const clock = document.querySelector("#time");
const status = document.querySelector("#game-status");
const error = document.querySelector("#error");
const retry = document.querySelector("#retry");
const formulaList = document.querySelector("#formulas");
const currentFront = document.querySelector("#current-front");
const currentFrontColor = currentFront.querySelector("[data-face-color]");
const localize = (key) => bridge.t("views.cube." + key);

let state = null;
let receivedAt = 0;
let errorKey = "";
let busy = false;
let renderedFormulas = "";
let scene;
try {
  scene = new CubeScene(board, (turn) => perform("turn", turn, true), () => state && !busy, updateOrientation);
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
    button.addEventListener("click", () => perform("turn", scene.orientation[index] + suffix));
    faces.append(button);
    faceButtons.push({ button, index, face, label });
  }
}

function updateOrientation() {
  if (!state || !scene?.orientation) return;
  const front = scene.orientation[0];
  const color = state.colors[FACE_ORDER.indexOf(front)];
  currentFrontColor.textContent = bridge.t("views.cube.faceColors." + color, localize("faceColors." + front));
  currentFront.style.setProperty("--face-color", color);
  currentFront.hidden = false;
  for (const { button, index } of faceButtons) {
    button.style.setProperty("--face-color", state.colors[FACE_ORDER.indexOf(scene.orientation[index])]);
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
  status.textContent = localize(state?.status ?? "loading");
  error.hidden = !errorKey;
  error.textContent = errorKey ? localize(errorKey) : "";
  retry.hidden = Boolean(state || busy || !errorKey);
  for (const button of document.querySelectorAll("button:not(#retry)")) {
    button.disabled = !scene || !state || (button.dataset.action === "undo" && !state.can_undo);
  }
}

function renderGame() {
  scene?.setState(state.faces, state.colors);
  updateOrientation();
  document.querySelector("#moves").textContent = state.move_count;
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
    formulaList.replaceChildren(...buttons);
    document.querySelector("#formula-field").hidden = buttons.length === 0;
    renderedFormulas = formulaSignature;
  }
  updateClock();
}

async function perform(action, notation = "", alreadyAnimated = false) {
  if (busy || scene?.draggingLayer || ((!scene || !state) && action !== "state")) return;
  busy = true;
  errorKey = "";
  updateInterface();
  try {
    let body = { action, notation };
    if (action === "formula") {
      const orientation = scene.orientation;
      const moves = state.formulas[notation].replace(/[FBLRUDfblrud]/g, (move) => {
        const face = move.toUpperCase();
        const mapped = orientation[FACE_ORDER.indexOf(face)];
        return move === face ? mapped : mapped.toLowerCase();
      });
      body = { action: "turn", notation: moves };
    }
    const next = action === "state"
      ? await bridge.apiGet(endpoint)
      : await bridge.apiPost(endpoint, body);
    if (scene && state && next.moves && !alreadyAnimated) {
      const moves = action === "undo"
        ? Array.from(next.moves).reverse().map((move) =>
          move === move.toUpperCase() ? move.toLowerCase() : move.toUpperCase()).join("")
        : next.moves;
      const responseTime = performance.now();
      await scene.animate(moves, action === "formula");
      if (next.status === "playing") next.elapsed_ms += Math.floor(performance.now() - responseTime);
    }
    state = next;
    receivedAt = performance.now();
    renderGame();
  } catch (caught) {
    if (alreadyAnimated) scene.setState(state.faces, state.colors);
    errorKey = caught.message === "invalid_moves" ? "invalidMoves" : "requestFailed";
  } finally {
    busy = false;
    updateInterface();
  }
}

for (const button of document.querySelectorAll("[data-action]:not(#auto-orbit, #reset-view)")) {
  button.addEventListener("click", () => perform(button.dataset.action));
}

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

bridge.onContext(({ locale, i18n }) => {
  document.documentElement.lang = i18n?.[locale] ? locale : "zh-CN";
  document.title = localize("title");
  for (const item of document.querySelectorAll("[data-i18n]")) {
    item.textContent = localize(item.dataset.i18n);
  }
  for (const button of formulaList.querySelectorAll("[data-formula]")) {
    const name = button.dataset.formula;
    button.textContent = bridge.t("views.cube.formulaNames." + name, name);
  }
  for (const button of document.querySelectorAll(".icon-button")) {
    button.title = localize(button.dataset.action);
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
