import * as THREE from "./vendor/three.module.min.js";
import { FACE_ORDER } from "./notation.js";
import { VIEW_CONFIG } from "./view-config.js";

const QUARTER_TURN = Math.PI / 2;
const AXIS_FACES = ["LR", "DU", "BF"];
const ARROW_DIRECTIONS = new Map([
  ["ArrowLeft", [-1, 0]], ["ArrowRight", [1, 0]], ["ArrowUp", [0, -1]], ["ArrowDown", [0, 1]],
]);

function swipeTurn(faceNormals, orientation, point, dx, dy, lockedFace) {
  const coordinates = point.toArray().map(Math.abs);
  const surfaceAxis = coordinates.indexOf(Math.max(...coordinates));
  const surfaceFace = AXIS_FACES[surfaceAxis][point.getComponent(surfaceAxis) < 0 ? 0 : 1];
  const surfaceNormal = faceNormals[FACE_ORDER.indexOf(surfaceFace)];

  // Convert the screen displacement to a displacement along the hit face's plane.
  const inverseView = orientation.clone().invert();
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
    const normal = faceNormals[FACE_ORDER.indexOf(face)];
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

export function bindCubeGestures(board, scene, faceNormals, onFaceTurn, canTurn, onGestureSnap) {
  const finishGesture = async (commit) => {
    const drag = scene.gesture;
    scene.gesture = null;
    board.classList.remove("is-turning", "is-dragging");
    if (!drag?.point) return;
    if (!drag.pivot) {
      scene.draggingLayer = false;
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
      await scene.animateTurn(drag.pivot, drag.axis, -drag.turns * QUARTER_TURN, -quarters * QUARTER_TURN, duration);
    } finally {
      scene.finishTurn(drag.pivot);
      scene.draggingLayer = false;
    }
    if (turn) onFaceTurn(turn);
  };
  const raycaster = new THREE.Raycaster();
  // Treat the grooves between stickers as part of the cube's hit area.
  const pickBox = new THREE.Box3(new THREE.Vector3(-1.5, -1.5, -1.5), new THREE.Vector3(1.5, 1.5, 1.5));
  board.addEventListener("pointerdown", (event) => {
    if (scene.gesture || scene.draggingLayer || scene.viewResetFrame || !event.isPrimary || event.button !== 0) return;
    const bounds = board.getBoundingClientRect();
    raycaster.setFromCamera(new THREE.Vector2(
      2 * (event.clientX - bounds.left) / bounds.width - 1,
      1 - 2 * (event.clientY - bounds.top) / bounds.height,
    ), scene.camera);
    const localRay = raycaster.ray.clone().applyMatrix4(scene.view.matrixWorld.clone().invert());
    let point = localRay.intersectBox(pickBox, new THREE.Vector3());
    // A center tile spans the middle interval along both axes of the hit face.
    if (point && point.toArray().filter((coordinate) => Math.abs(coordinate) < 0.5).length === 2) {
      point = null;
    }
    if (point && !canTurn()) return;
    scene.followingTurns = false;
    scene.draggingLayer = Boolean(point);
    scene.gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, point };
    board.setPointerCapture(event.pointerId);
    board.classList.add(point ? "is-turning" : "is-dragging");
  });
  board.addEventListener("pointermove", (event) => {
    const drag = scene.gesture;
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (drag.point) {
      if (!drag.pivot && Math.hypot(dx, dy) < VIEW_CONFIG.turnStartPixels) return;
      const swipe = swipeTurn(faceNormals, scene.view.quaternion, drag.point, dx, dy, drag.face);
      if (!swipe) return;
      if (swipe.face) {
        if (!drag.pivot) {
          drag.face = swipe.face;
          drag.axis = faceNormals[FACE_ORDER.indexOf(drag.face)];
          drag.pivot = scene.beginTurn(drag.axis);
        }
        const unitsPerPixel = (scene.camera.right - scene.camera.left) / board.clientWidth;
        drag.turns = THREE.MathUtils.clamp(
          swipe.distance * unitsPerPixel / VIEW_CONFIG.dragUnitsPerQuarterTurn, -200, 200,
        );
        drag.pivot.setRotationFromAxisAngle(drag.axis, -drag.turns * QUARTER_TURN);
        if (!drag.frame) {
          drag.frame = requestAnimationFrame(() => {
            drag.frame = 0;
            scene.draw();
          });
        }
        return;
      }
      drag.point = null;
      scene.draggingLayer = false;
      board.classList.replace("is-turning", "is-dragging");
    }
    scene.orbit(dx * VIEW_CONFIG.orbitRadiansPerPixel, dy * VIEW_CONFIG.orbitRadiansPerPixel);
    drag.x = event.clientX;
    drag.y = event.clientY;
  });
  board.addEventListener("pointerup", (event) => {
    if (scene.gesture?.id === event.pointerId) finishGesture(true);
  });
  board.addEventListener("lostpointercapture", (event) => {
    if (scene.gesture?.id === event.pointerId) finishGesture(false);
  });
  board.addEventListener("keydown", (event) => {
    const direction = ARROW_DIRECTIONS.get(event.key);
    if (scene.gesture || scene.viewResetFrame || !direction) return;
    event.preventDefault();
    const [yaw, pitch] = direction;
    scene.orbit(yaw * VIEW_CONFIG.orbitRadiansPerKey, pitch * VIEW_CONFIG.orbitRadiansPerKey);
  });
}
