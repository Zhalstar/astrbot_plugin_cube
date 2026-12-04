import { Euler, MathUtils, Quaternion, Vector3 } from "./vendor/three.module.min.js";

function chooseTurnView(orientation, axes, index) {
  const face = axes[index];
  const upcoming = axes.slice(index + 1, index + 4);
  const up = new Vector3(0, 1, 0).applyQuaternion(orientation);
  const front = new Vector3(0, 0, 1).applyQuaternion(orientation);
  const right = new Vector3(1, 0, 0).applyQuaternion(orientation);
  // Recover ZXY angles by undoing screen roll before measuring horizontal heading.
  const startRoll = Math.atan2(-up.x, up.y);
  const screenRight = new Vector3(Math.cos(startRoll), Math.sin(startRoll), 0);
  const startYaw = Math.atan2(front.dot(screenRight), right.dot(screenRight));
  const startPitch = Math.asin(MathUtils.clamp(up.z, -1, 1));
  const minPitch = MathUtils.degToRad(-28);
  const maxPitch = MathUtils.degToRad(38);
  const maxRoll = MathUtils.degToRad(12);
  const withinLimits = Math.abs(startRoll) <= maxRoll + 1e-6
    && startPitch >= minPitch - 1e-6 && startPitch <= maxPitch + 1e-6;
  const visibility = face.clone().applyQuaternion(orientation).z;

  const nextTopOrBottom = upcoming.find((next) => next.y !== 0);
  let pitch = MathUtils.clamp(startPitch, MathUtils.degToRad(16), maxPitch);
  if (face.y < 0) pitch = minPitch;
  else if (face.y > 0) pitch = Math.max(pitch, MathUtils.degToRad(26));
  else if (nextTopOrBottom?.y < 0 && startPitch < 0) pitch = Math.max(minPitch, startPitch);
  if (withinLimits && visibility >= 0.38 && Math.abs(pitch - startPitch) < 1e-6) return null;

  let yaw = startYaw;
  let roll = withinLimits ? startRoll : 0;
  if (face.y === 0 && visibility < 0.38) {
    const weights = [0.72, 0.4, 0.2];
    const faceYaw = Math.atan2(-face.x, face.z);
    const oblique = Math.acos(0.5 / Math.cos(pitch));
    const maxYaw = MathUtils.degToRad(120);
    let bestScore = -Infinity;
    for (const offset of [-oblique, oblique]) {
      const delta = faceYaw + offset - startYaw;
      const shortest = Math.atan2(Math.sin(delta), Math.cos(delta));
      const turn = MathUtils.clamp(shortest, -maxYaw, maxYaw);
      const target = new Quaternion().setFromEuler(new Euler(pitch, startYaw + turn, 0, "ZXY"));
      const visibility = face.clone().applyQuaternion(target).z;
      let score = -Math.abs(turn) - 3 * Math.max(0, 0.5 - visibility);
      for (const [step, next] of upcoming.entries()) {
        score += Math.max(0, next.clone().applyQuaternion(target).z) * weights[step];
      }
      if (score > bestScore) {
        bestScore = score;
        yaw = startYaw + turn;
        roll = MathUtils.clamp(turn / 4, -maxRoll, maxRoll);
      }
    }
  }

  return {
    from: withinLimits ? new Euler(startPitch, startYaw, startRoll, "ZXY") : null,
    to: new Euler(pitch, yaw, roll, "ZXY"),
  };
}

export function planTurnViews(orientation, axes, stepDuration, degreesPerSecond) {
  const halfStep = stepDuration / 2;
  const anglePerStep = MathUtils.degToRad(degreesPerSecond) * stepDuration / 1000;
  const planned = orientation.clone();
  // Anchor the view at each turn's midpoint so camera motion can cross a turn boundary.
  const segments = axes.map((axis, index) => {
    let target = chooseTurnView(planned, axes, index);
    let lead = 1;
    if (!target) {
      for (let ahead = 1; ahead <= 2 && index + ahead < axes.length; ahead++) {
        target = chooseTurnView(planned, axes, index + ahead);
        if (target) {
          lead = ahead === 1 ? 0.6 : 0.3;
          break;
        }
      }
    }
    if (!target) return null;

    const start = planned.clone();
    const { from, to } = target;
    const end = new Quaternion().setFromEuler(to);
    const distance = start.angleTo(end);
    if (distance < 1e-6) return null;
    const angles = from?.clone();
    const interpolate = (output, progress) => {
      if (from) {
        angles.set(
          MathUtils.lerp(from.x, to.x, progress),
          MathUtils.lerp(from.y, to.y, progress),
          MathUtils.lerp(from.z, to.z, progress),
          to.order,
        );
        output.setFromEuler(angles);
      } else {
        output.slerpQuaternions(start, end, progress);
      }
    };
    let travel = Math.min(lead, anglePerStep * (index === 0 ? 0.5 : 1) / distance);
    interpolate(planned, travel);
    if (lead < 1) {
      // Ease toward the next face only while the active face stays readable.
      const normal = new Vector3();
      while (travel * distance > MathUtils.degToRad(2)
          && normal.copy(axis).applyQuaternion(planned).z < 0.38) {
        travel /= 2;
        interpolate(planned, travel);
      }
      if (travel * distance <= MathUtils.degToRad(2)) {
        planned.copy(start);
        return null;
      }
    }
    return (output, progress) => interpolate(output, travel * MathUtils.smoothstep(progress, 0, 1));
  });

  return segments.map((segment, index) => {
    const next = segments[index + 1];
    if (!segment && !next) return null;
    return (output, elapsed) => {
      if (elapsed >= halfStep && next) next(output, (elapsed - halfStep) / stepDuration);
      else if (segment) segment(output, index === 0 ? elapsed / halfStep : 0.5 + elapsed / stepDuration);
    };
  });
}
