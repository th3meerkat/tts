import { describe, expect, it, vi } from "vitest";
import { MAX_RANDOM_SEED, parseSeed, randomSeed } from "./seed";

describe("randomSeed", () => {
  it("returns an integer in 0..2^31-1 different from the excluded one", () => {
    vi.spyOn(Math, "random").mockReturnValueOnce(0).mockReturnValueOnce(0.5);
    const seed = randomSeed(0n);
    expect(seed).not.toBe(0n);
    expect(seed >= 0n && seed <= MAX_RANDOM_SEED).toBe(true);
  });
});

describe("parseSeed", () => {
  it("accepts integers up to 2^64-1 and rejects anything else", () => {
    expect(parseSeed("42")).toBe(42n);
    expect(parseSeed(" 18446744073709551615 ")).toBe(18446744073709551615n);
    expect(parseSeed("18446744073709551616")).toBeNull();
    expect(parseSeed("-1")).toBeNull();
    expect(parseSeed("1.5")).toBeNull();
    expect(parseSeed("")).toBeNull();
  });
});
