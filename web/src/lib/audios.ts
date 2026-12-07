import type { Audio } from "../api/types";

export const ROOT_FOLDER = "";

export interface AudioGroup {
  folder: string;
  audios: Audio[];
}

/** Sorts audios newest first by their modification time. */
function newestFirst(a: Audio, b: Audio): number {
  return Date.parse(b.modified) - Date.parse(a.modified);
}

/** Groups audios by folder: the out/ root first, then subfolders by their newest audio; newest first inside each. */
export function groupAudios(audios: readonly Audio[]): AudioGroup[] {
  const byFolder = new Map<string, Audio[]>();
  for (const audio of audios) {
    const list = byFolder.get(audio.folder) ?? [];
    list.push(audio);
    byFolder.set(audio.folder, list);
  }
  const groups = [...byFolder].map(([folder, list]) => ({ folder, audios: [...list].sort(newestFirst) }));
  return groups.sort((a, b) => {
    if (a.folder === ROOT_FOLDER) return -1;
    if (b.folder === ROOT_FOLDER) return 1;
    return newestFirst(a.audios[0] as Audio, b.audios[0] as Audio);
  });
}
