export const VIEW_CONFIG = {
  // Smaller values make a layer turn start sooner or follow the pointer faster.
  turnStartPixels: 6,
  dragUnitsPerQuarterTurn: 3,
  edgeOnSensitivityFloor: 0.25,

  orbitRadiansPerPixel: 0.008,
  orbitRadiansPerKey: 0.15,
  autoOrbitRadiansPerSecond: 0.45,
  viewResetDurationMs: 360,

  // Degrees required to snap forward to the next quarter turn on release (0 to 90).
  snapThresholdDegrees: 20,
  snapDurationScaleMs: 140,
  snapMaxDurationMs: 150,
  quarterTurnDurationMs: 155,
  halfTurnDurationMs: 225,
  // A multiplier below 1 slows formula playback down.
  formulaAnimationSpeed: 0.55,
  maxAnimatedTurns: 24,

  initialPitchRadians: 0.43,
  initialYawRadians: -0.63,
  cameraHalfHeight: 2.65,
  toneMappingExposure: 1.05,
  maxPixelRatio: 2,
};
