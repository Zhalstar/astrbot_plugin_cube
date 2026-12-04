import * as THREE from "./vendor/three.module.min.js";
import { planTurnViews } from "./smart-view.js";
import { VIEW_CONFIG } from "./view-config.js";

export const FACE_ORDER = "FBLRUD";
const FACE_NORMALS = [
  [0, 0, 1], [0, 0, -1], [-1, 0, 0], [1, 0, 0], [0, 1, 0], [0, -1, 0],
].map((coordinates) => new THREE.Vector3(...coordinates));
const FACE_ROTATIONS = [
  [0, 0, 0], [0, Math.PI, 0], [0, -Math.PI / 2, 0],
  [0, Math.PI / 2, 0], [-Math.PI / 2, 0, 0], [Math.PI / 2, 0, 0],
].map((angles) => new THREE.Quaternion().setFromEuler(new THREE.Euler(...angles)));
const AXIS_FACES = ["LR", "DU", "BF"];
const QUARTER_TURN = Math.PI / 2;

function roundedBlock(half, radius, depth, bevel) {
  const outline = new THREE.Shape();
  outline.moveTo(-half + radius, -half);
  outline.lineTo(half - radius, -half);
  outline.quadraticCurveTo(half, -half, half, -half + radius);
  outline.lineTo(half, half - radius);
  outline.quadraticCurveTo(half, half, half - radius, half);
  outline.lineTo(-half + radius, half);
  outline.quadraticCurveTo(-half, half, -half, half - radius);
  outline.lineTo(-half, -half + radius);
  outline.quadraticCurveTo(-half, -half, -half + radius, -half);
  const geometry = new THREE.ExtrudeGeometry(outline, {
    depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel,
    bevelSegments: 3, curveSegments: 4,
  });
  geometry.translate(0, 0, -depth / 2);
  return geometry;
}

export class CubeScene {
  constructor(board, onFaceTurn, canTurn, onOrientationChange, onGestureSnap) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, VIEW_CONFIG.maxPixelRatio));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = VIEW_CONFIG.toneMappingExposure;
    this.renderer.domElement.setAttribute("aria-hidden", "true");
    board.append(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-3, 3, 3, -3, 0.1, 30);
    this.camera.position.z = 10;
    this.view = new THREE.Group();
    this.view.rotation.set(VIEW_CONFIG.initialPitchRadians, VIEW_CONFIG.initialYawRadians, 0, "XYZ");
    this.initialView = this.view.quaternion.clone();
    this.onOrientationChange = onOrientationChange;
    this.scene.add(this.view, new THREE.HemisphereLight(0xffffff, 0x8ba0bf, 2.2));
    const light = new THREE.DirectionalLight(0xffffff, 2.6);
    light.position.set(-3, 6, 5);
    this.scene.add(light);

    const body = roundedBlock(0.424, 0.055, 0.848, 0.055);
    const sticker = roundedBlock(0.378, 0.065, 0.022, 0.009);
    const plastic = new THREE.MeshStandardMaterial({ color: 0x252a30, roughness: 0.36 });
    this.cubies = [];
    this.positions = new Map();
    for (let x = -1; x <= 1; x++) {
      for (let y = -1; y <= 1; y++) {
        for (let z = -1; z <= 1; z++) {
          if (x === 0 && y === 0 && z === 0) continue;
          const origin = new THREE.Vector3(x, y, z);
          const group = new THREE.Group();
          group.position.copy(origin);
          group.add(new THREE.Mesh(body, plastic));
          const stickers = FACE_NORMALS.map((normal, face) => {
            if (origin.dot(normal) !== 1) return null;
            const material = new THREE.MeshStandardMaterial({ color: 0x4b545b, roughness: 0.38 });
            const tile = new THREE.Mesh(sticker, material);
            tile.position.copy(normal).multiplyScalar(0.488);
            tile.quaternion.copy(FACE_ROTATIONS[face]);
            group.add(tile);
            return material;
          });
          const cubie = { group, origin, stickers };
          this.view.add(group);
          this.cubies.push(cubie);
          this.positions.set(origin.toArray().join(","), cubie);
        }
      }
    }

    new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (!width || !height) return;
      const style = getComputedStyle(board);
      const mobile = style.getPropertyValue("--cube-mobile-layout").trim() === "1";
      const panelOpen = style.getPropertyValue("--formula-panel-open").trim() === "1";
      const halfHeight = mobile ? VIEW_CONFIG.mobileCameraHalfHeight : VIEW_CONFIG.desktopCameraHalfHeight;
      const scale = panelOpen ? VIEW_CONFIG.formulaPanelCubeScale : 1;
      const vertical = (halfHeight / scale) * Math.max(1, height / width);
      const horizontal = vertical * width / height;
      Object.assign(this.camera, { left: -horizontal, right: horizontal, top: vertical, bottom: -vertical });
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(width, height, false);
      this.draw();
    }).observe(board);

    this.gesture = null;
    this.draggingLayer = false;
    this.autoOrbitFrame = 0;
    this.viewResetFrame = 0;
    this.smartView = true;
    this.followingTurns = false;
    const finishGesture = async (commit) => {
      const drag = this.gesture;
      this.gesture = null;
      board.classList.remove("is-turning", "is-dragging");
      if (!drag?.point) return;
      if (!drag.pivot) {
        this.draggingLayer = false;
        return;
      }
      cancelAnimationFrame(drag.frame);
      const magnitude = Math.abs(drag.turns);
      const fullTurns = Math.floor(magnitude);
      const remainingDegrees = (magnitude - fullTurns) * 90;
      const snapForward = remainingDegrees > 0 && remainingDegrees >= VIEW_CONFIG.snapThresholdDegrees;
      const quarters = commit ? Math.sign(drag.turns) * (fullTurns + Number(snapForward)) : 0;
      const suffix = ["", "", "2", "'"][((quarters % 4) + 4) % 4];
      const turn = quarters % 4 ? drag.face + suffix : "";
      if (turn) onGestureSnap(turn);
      const duration = Math.min(
        VIEW_CONFIG.snapMaxDurationMs,
        VIEW_CONFIG.snapDurationScaleMs * Math.sqrt(Math.abs(drag.turns - quarters)),
      );
      try {
        await this.animateTurn(drag.pivot, drag.axis, -drag.turns * QUARTER_TURN, -quarters * QUARTER_TURN, duration);
      } finally {
        this.finishTurn(drag.pivot);
        this.draggingLayer = false;
      }
      if (turn) onFaceTurn(turn);
    };
    const raycaster = new THREE.Raycaster();
    // Treat the grooves between stickers as part of the cube's hit area.
    const pickBox = new THREE.Box3(new THREE.Vector3(-1.5, -1.5, -1.5), new THREE.Vector3(1.5, 1.5, 1.5));
    board.addEventListener("pointerdown", (event) => {
      if (this.gesture || this.draggingLayer || this.viewResetFrame || !event.isPrimary || event.button !== 0) return;
      const bounds = board.getBoundingClientRect();
      raycaster.setFromCamera(new THREE.Vector2(
        2 * (event.clientX - bounds.left) / bounds.width - 1,
        1 - 2 * (event.clientY - bounds.top) / bounds.height,
      ), this.camera);
      const localRay = raycaster.ray.clone().applyMatrix4(this.view.matrixWorld.clone().invert());
      let point = localRay.intersectBox(pickBox, new THREE.Vector3());
      // A center tile spans the middle interval along both axes of the hit face.
      if (point && point.toArray().filter((coordinate) => Math.abs(coordinate) < 0.5).length === 2) {
        point = null;
      }
      if (point && !canTurn()) return;
      this.followingTurns = false;
      this.draggingLayer = Boolean(point);
      this.gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, point };
      board.setPointerCapture(event.pointerId);
      board.classList.add(point ? "is-turning" : "is-dragging");
    });
    board.addEventListener("pointermove", (event) => {
      const drag = this.gesture;
      if (drag?.id !== event.pointerId) return;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (drag.point) {
        if (!drag.pivot && Math.hypot(dx, dy) < VIEW_CONFIG.turnStartPixels) return;
        const swipe = this.swipeTurn(drag.point, dx, dy, drag.face);
        if (!swipe) return;
        if (swipe.face) {
          if (!drag.pivot) {
            drag.face = swipe.face;
            drag.axis = FACE_NORMALS[FACE_ORDER.indexOf(drag.face)];
            drag.pivot = this.beginTurn(drag.axis);
          }
          const unitsPerPixel = (this.camera.right - this.camera.left) / board.clientWidth;
          drag.turns = THREE.MathUtils.clamp(
            swipe.distance * unitsPerPixel / VIEW_CONFIG.dragUnitsPerQuarterTurn, -200, 200,
          );
          drag.pivot.setRotationFromAxisAngle(drag.axis, -drag.turns * QUARTER_TURN);
          if (!drag.frame) {
            drag.frame = requestAnimationFrame(() => {
              drag.frame = 0;
              this.draw();
            });
          }
          return;
        }
        drag.point = null;
        this.draggingLayer = false;
        board.classList.replace("is-turning", "is-dragging");
      }
      this.orbit(dx * VIEW_CONFIG.orbitRadiansPerPixel, dy * VIEW_CONFIG.orbitRadiansPerPixel);
      drag.x = event.clientX;
      drag.y = event.clientY;
    });
    board.addEventListener("pointerup", (event) => {
      if (this.gesture?.id === event.pointerId) finishGesture(true);
    });
    board.addEventListener("lostpointercapture", (event) => {
      if (this.gesture?.id === event.pointerId) finishGesture(false);
    });
    board.addEventListener("keydown", (event) => {
      const angles = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      if (this.gesture || this.viewResetFrame || !(event.key in angles)) return;
      event.preventDefault();
      const [yaw, pitch] = angles[event.key];
      this.orbit(yaw * VIEW_CONFIG.orbitRadiansPerKey, pitch * VIEW_CONFIG.orbitRadiansPerKey);
    });
  }

  swipeTurn(point, dx, dy, lockedFace) {
    const coordinates = point.toArray().map(Math.abs);
    const surfaceAxis = coordinates.indexOf(Math.max(...coordinates));
    const surfaceFace = AXIS_FACES[surfaceAxis][point.getComponent(surfaceAxis) < 0 ? 0 : 1];
    const surfaceNormal = FACE_NORMALS[FACE_ORDER.indexOf(surfaceFace)];

    // Convert the screen displacement to a displacement along the hit face's plane.
    const inverseView = this.view.quaternion.clone().invert();
    const swipe = new THREE.Vector3(dx, -dy, 0).applyQuaternion(inverseView);
    const sightline = new THREE.Vector3(0, 0, 1).applyQuaternion(inverseView);
    const facing = sightline.dot(surfaceNormal);
    if (Math.abs(facing) < 1e-6) return null;
    swipe.addScaledVector(sightline, -swipe.dot(surfaceNormal) / facing);

    let turn = null;
    for (const [axis, faces] of AXIS_FACES.entries()) {
      if (axis === surfaceAxis) continue;
      const coordinate = point.getComponent(axis);
      const face = faces[coordinate < 0 ? 0 : 1];
      if (lockedFace && face !== lockedFace) continue;
      const normal = FACE_NORMALS[FACE_ORDER.indexOf(face)];
      const clockwise = surfaceNormal.clone().cross(normal);
      const alignment = swipe.dot(clockwise);
      if (!turn || Math.abs(alignment) > Math.abs(turn.distance)) {
        // A gesture along the middle slice orbits the camera.
        turn = { face: Math.abs(coordinate) < 0.5 ? null : face, distance: alignment };
      }
    }
    // Nearly edge-on faces amplify the plane projection. Limit the drag sensitivity there.
    if (turn) turn.distance *= Math.min(1, Math.abs(facing) / VIEW_CONFIG.edgeOnSensitivityFloor);
    return turn;
  }

  orbit(yaw, pitch) {
    const axis = new THREE.Vector3(pitch, yaw, 0);
    const angle = axis.length();
    if (!angle) return;
    this.followingTurns = false;
    // Premultiply so the orbit axes stay aligned with the screen as the cube turns.
    const rotation = new THREE.Quaternion().setFromAxisAngle(axis.divideScalar(angle), angle);
    this.view.quaternion.premultiply(rotation);
    this.draw();
  }

  resetView() {
    if (this.gesture || this.viewResetFrame) return;
    this.followingTurns = false;

    const from = this.view.quaternion.clone();
    const duration = VIEW_CONFIG.viewResetDurationMs;
    if (from.angleTo(this.initialView) < 1e-6 || duration <= 0 ||
        window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      this.view.quaternion.copy(this.initialView);
      this.draw();
      return;
    }

    const start = performance.now();
    const frame = (time) => {
      const progress = THREE.MathUtils.clamp((time - start) / duration, 0, 1);
      const ease = progress * progress * (3 - 2 * progress);
      this.view.quaternion.slerpQuaternions(from, this.initialView, ease);
      this.draw();
      this.viewResetFrame = progress < 1 ? requestAnimationFrame(frame) : 0;
    };
    this.viewResetFrame = requestAnimationFrame(frame);
  }

  setAutoOrbit(enabled) {
    cancelAnimationFrame(this.autoOrbitFrame);
    this.autoOrbitFrame = 0;
    if (!enabled) return;
    this.followingTurns = false;

    const axis = FACE_NORMALS[FACE_ORDER.indexOf("U")];
    let previousTime = null;
    const frame = (time) => {
      if (previousTime !== null && !this.gesture && !this.draggingLayer && !this.viewResetFrame) {
        const seconds = Math.min((time - previousTime) / 1000, 0.05);
        this.view.rotateOnAxis(axis, seconds * VIEW_CONFIG.autoOrbitRadiansPerSecond);
        this.draw();
      }
      previousTime = time;
      this.autoOrbitFrame = requestAnimationFrame(frame);
    };
    this.autoOrbitFrame = requestAnimationFrame(frame);
  }

  setSmartView(enabled) {
    this.smartView = enabled;
    if (!enabled) this.followingTurns = false;
  }

  draw() {
    this.renderer.render(this.scene, this.camera);
    // Choose perpendicular front and up faces in screen space, then derive a right-handed frame.
    const screenNormals = FACE_NORMALS.map((normal) => normal.clone().applyQuaternion(this.view.quaternion));
    let front = 0;
    for (const [index, normal] of screenNormals.entries()) {
      if (normal.z > screenNormals[front].z + 1e-10) front = index;
    }
    let up = -1;
    for (const [index, normal] of screenNormals.entries()) {
      if (FACE_NORMALS[index].dot(FACE_NORMALS[front]) !== 0) continue;
      if (up < 0 || normal.y > screenNormals[up].y) up = index;
    }
    const rightNormal = FACE_NORMALS[up].clone().cross(FACE_NORMALS[front]);
    const right = FACE_NORMALS.findIndex((normal) => normal.equals(rightNormal));
    // Opposite faces are adjacent pairs in FACE_ORDER.
    const orientation = [front, front ^ 1, right ^ 1, right, up, up ^ 1].map((index) => FACE_ORDER[index]).join("");
    if (orientation !== this.orientation) {
      this.orientation = orientation;
      this.onOrientationChange();
    }
  }

  setState(faces, colors) {
    // Reset the cubies and map CubeCore's face rows onto the six outward normals.
    for (const { group, origin } of this.cubies) {
      group.position.copy(origin);
      group.quaternion.identity();
    }
    faces.forEach((rows, face) => {
      rows.forEach((row, y) => {
        row.forEach((id, x) => {
          const position = new THREE.Vector3(x - 1, 1 - y, 1)
            .applyQuaternion(FACE_ROTATIONS[face]).round();
          const { stickers } = this.positions.get(position.toArray().join(","));
          stickers[face].color.set(colors[Math.floor((id - 1) / 9)]);
        });
      });
    });
    this.draw();
  }

  beginTurn(axis) {
    const pivot = new THREE.Group();
    this.view.add(pivot);
    for (const { group } of this.cubies) {
      if (group.position.dot(axis) > 0.5) pivot.attach(group);
    }
    return pivot;
  }

  finishTurn(pivot) {
    for (const cubie of [...pivot.children]) {
      this.view.attach(cubie);
      cubie.position.round();
    }
    pivot.removeFromParent();
  }

  async animateTurn(pivot, axis, from, to, duration, sampleView = null, stepDuration = duration) {
    if (!stepDuration || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      pivot.setRotationFromAxisAngle(axis, to);
      this.draw();
      return;
    }
    await new Promise((resolve) => {
      const start = performance.now();
      const turnDelay = sampleView && axis.y !== 0 ? Math.min(stepDuration - duration, stepDuration * 0.1) : 0;
      const frame = (time) => {
        const elapsed = THREE.MathUtils.clamp(time - start, 0, stepDuration);
        const following = sampleView && this.followingTurns;
        if (following) sampleView(this.view.quaternion, elapsed);
        const ease = duration ? THREE.MathUtils.smoothstep(elapsed - turnDelay, 0, duration) : 1;
        pivot.setRotationFromAxisAngle(axis, THREE.MathUtils.lerp(from, to, ease));
        this.draw();
        if (ease < 1 || (following && elapsed < stepDuration)) requestAnimationFrame(frame);
        else {
          const remaining = start + stepDuration - performance.now();
          if (remaining > 0) setTimeout(resolve, remaining);
          else resolve();
        }
      };
      requestAnimationFrame(frame);
    });
  }

  async animate(moves, { isPreview = false, playbackNotation = "" } = {}) {
    if (!isPreview && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const stepDuration = playbackNotation ? VIEW_CONFIG.playbackStepDurationMs : undefined;
    if (stepDuration !== undefined && stepDuration <= 0) return;
    const motionFraction = THREE.MathUtils.clamp(VIEW_CONFIG.playbackMotionFraction, 0, 1);

    // Keep written turn boundaries so R R takes two steps and R2 takes one.
    const turns = playbackNotation
      ? Array.from(
        playbackNotation.replace(/\s+/g, "").matchAll(/([FBLRUDfblrud])(2)?(['′’])?/g),
        ([, face, twice, inverse]) => (inverse ? face.toLowerCase() : face).repeat(twice ? 2 : 1),
      )
      : moves.match(/([FBLRUDfblrud])\1?/g) || [];

    const axes = turns.map(([move]) => FACE_NORMALS[FACE_ORDER.indexOf(move.toUpperCase())]);
    this.followingTurns = stepDuration > 0 && this.smartView && VIEW_CONFIG.smartViewDegreesPerSecond > 0
      && !this.gesture && !this.viewResetFrame && !this.autoOrbitFrame;
    try {
      const camera = this.followingTurns
        ? planTurnViews(this.view.quaternion, axes, stepDuration, VIEW_CONFIG.smartViewDegreesPerSecond)
        : null;
      for (const [index, turn] of turns.entries()) {
        const move = turn[0];
        const axis = axes[index];
        const twice = turn.length === 2;
        const angle = (move === move.toUpperCase() ? -1 : 1) * (twice ? 2 : 1) * QUARTER_TURN;
        const pivot = this.beginTurn(axis);
        const duration = stepDuration !== undefined
          ? stepDuration * motionFraction
          : twice ? VIEW_CONFIG.halfTurnDurationMs : VIEW_CONFIG.quarterTurnDurationMs;
        const sampleView = this.followingTurns ? camera?.[index] : null;
        try {
          await this.animateTurn(pivot, axis, 0, angle, duration, sampleView, stepDuration);
        } finally {
          this.finishTurn(pivot);
        }
      }
    } finally {
      this.followingTurns = false;
    }
  }
}
