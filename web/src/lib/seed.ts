export const DEFAULT_SEED = 42n;
export const MAX_RANDOM_SEED = 2n ** 31n - 1n;
export const MAX_SEED = 2n ** 64n - 1n;
const INTEGER_PATTERN = /^\d+$/;

/** Returns a random seed in 0..2^31-1 that differs from `exclude`. */
export function randomSeed(exclude: bigint | null): bigint {
  const range = Number(MAX_RANDOM_SEED) + 1;
  let seed: bigint;
  do {
    seed = BigInt(Math.floor(Math.random() * range));
  } while (seed === exclude);
  return seed;
}

/** Parses a seed field value; returns null unless it is an integer in 0..2^64-1. */
export function parseSeed(value: string): bigint | null {
  const trimmed = value.trim();
  if (!INTEGER_PATTERN.test(trimmed)) return null;
  const seed = BigInt(trimmed);
  return seed <= MAX_SEED ? seed : null;
}
