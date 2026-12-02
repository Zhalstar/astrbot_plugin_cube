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
  doubleTapWindowMs: 180,
  // A multiplier below 1 slows formula playback down.
  formulaAnimationSpeed: 0.55,
  maxAnimatedTurns: 24,

  initialPitchRadians: Math.atan(Math.SQRT1_2),
  initialYawRadians: Math.PI / 4,
  // Smaller values make the cube look larger.
  desktopCameraHalfHeight: 3,
  mobileCameraHalfHeight: 2.5,
  // Scale the cube only while the mobile formula panel is open.
  formulaPanelCubeScale: 1,
  toneMappingExposure: 1.05,
  maxPixelRatio: 2,
};
