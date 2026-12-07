import { audioFileUrl } from "../../../api/client";

/** Native audio player for a file under out/, loaded lazily. */
export function AudioPlayer({ path }: { path: string }) {
  return <audio className="player" controls preload="none" src={audioFileUrl(path)} />;
}
