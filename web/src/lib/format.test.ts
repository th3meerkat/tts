import { describe, expect, it } from "vitest";
import { formatBytes, formatClock, parseServerTime } from "./format";

describe("formatClock", () => {
  it("formats seconds as m:ss or h:mm:ss", () => {
    expect(formatClock(37)).toBe("0:37");
    expect(formatClock(102.6)).toBe("1:42");
    expect(formatClock(3725)).toBe("1:02:05");
    expect(formatClock(-3)).toBe("0:00");
  });
});

describe("formatBytes", () => {
  it("uses KB and MB", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5,0 MB");
  });
});

describe("parseServerTime", () => {
  it("treats times without offset as UTC", () => {
    expect(parseServerTime("2026-01-01T00:00:00")).toBe(Date.UTC(2026, 0, 1));
    expect(parseServerTime("2026-01-01T00:00:00+00:00")).toBe(Date.UTC(2026, 0, 1));
  });
});
