export const VIEW_CONFIG = {
  // Smaller values make a layer turn start sooner or follow the pointer faster.
  turnStartPixels: 6,
  dragUnitsPerQuarterTurn: 3,
  edgeOnSensitivityFloor: 0.25,

  orbitRadiansPerPixel: 0.008,
  orbitRadiansPerKey: 0.15,
  autoOrbitRadiansPerSecond: 0.45,
  // Smaller values slow smart view. Set to 0 to skip camera motion.
  smartViewDegreesPerSecond: 180,
  viewResetDurationMs: 360,

  // Degrees required to snap forward to the next quarter turn on release (0 to 90).
  snapThresholdDegrees: 20,
  snapDurationScaleMs: 140,
  snapMaxDurationMs: 150,
  quarterTurnDurationMs: 155,
  halfTurnDurationMs: 225,
  doubleTapWindowMs: 180,
  // Time per OBTM step for formulas and solutions, including camera motion. Set to 0 to skip playback.
  playbackStepDurationMs: 300,
  // Fraction of each playback step spent turning the layer.
  playbackMotionFraction: 0.8,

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
