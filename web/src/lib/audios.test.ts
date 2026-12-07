import { describe, expect, it } from "vitest";
import { audioDownloadUrl, audioFileUrl } from "../api/client";
import type { Audio } from "../api/types";
import { groupAudios } from "./audios";

/** Builds an Audio fixture. */
function audio(path: string, modified: string): Audio {
  const slash = path.lastIndexOf("/");
  return {
    path,
    folder: slash === -1 ? "" : path.slice(0, slash),
    name: path.slice(slash + 1),
    size: 1,
    duration: 1,
    modified,
    meta: null,
  };
}

describe("groupAudios", () => {
  it("puts the root folder first, then subfolders by their newest audio, each newest first", () => {
    const groups = groupAudios([
      audio("zeta/a.wav", "2026-01-06T10:00:00+01:00"),
      audio("old.wav", "2026-01-01T10:00:00+01:00"),
      audio("alpha/b.wav", "2026-01-01T10:00:00+01:00"),
      audio("new.wav", "2026-01-05T10:00:00+01:00"),
      audio("alpha/c.wav", "2026-01-04T10:00:00+01:00"),
    ]);
    expect(groups.map((g) => g.folder)).toEqual(["", "zeta", "alpha"]);
    expect(groups[0]?.audios.map((a) => a.name)).toEqual(["new.wav", "old.wav"]);
    expect(groups[2]?.audios.map((a) => a.name)).toEqual(["c.wav", "b.wav"]);
  });

  it("compares dates across timezone offsets", () => {
    const groups = groupAudios([
      audio("a.wav", "2026-01-01T10:00:00+02:00"),
      audio("b.wav", "2026-01-01T09:30:00+00:00"),
    ]);
    expect(groups[0]?.audios.map((a) => a.name)).toEqual(["b.wav", "a.wav"]);
  });

  it("omits the root group when it is empty", () => {
    const groups = groupAudios([audio("sub/a.wav", "2026-01-01T10:00:00+00:00")]);
    expect(groups.map((g) => g.folder)).toEqual(["sub"]);
  });
});

describe("audio URLs", () => {
  it("encodes each path segment and keeps the slashes", () => {
    expect(audioFileUrl("my folder/ana 1#.wav")).toBe("/api/audio-files/my%20folder/ana%201%23.wav");
    expect(audioFileUrl("a/b/c d.wav")).toBe("/api/audio-files/a/b/c%20d.wav");
  });

  it("adds the download flag", () => {
    expect(audioDownloadUrl("x y.wav")).toBe("/api/audio-files/x%20y.wav?download=1");
  });
});
