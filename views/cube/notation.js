export const FACE_ORDER = "FBLRUD";

// Keep written turn boundaries so R R takes two steps and R2 takes one.
export function expandTurns(notation) {
  return Array.from(
    notation.replace(/\s+/g, "").matchAll(/([FBLRUDfblrud])(2)?(['′’])?/g),
    ([, face, twice, inverse]) => (inverse ? face.toLowerCase() : face).repeat(twice ? 2 : 1),
  );
}

export function invertMoves(moves) {
  return Array.from(moves).reverse().map((move) =>
    move === move.toUpperCase() ? move.toLowerCase() : move.toUpperCase()
  ).join("");
}
