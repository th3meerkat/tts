import { api } from "../../api/client";
import { useApiList } from "../../hooks/useApiList";
import { AudiosSection } from "./audios/AudiosSection";
import { GenerateSection } from "./generate/GenerateSection";
import { ProfilesSection } from "./profiles/ProfilesSection";

/** Fish Audio S2-Pro tab: profiles, generation and the audio library. */
export function FishS2ProTab() {
  const profiles = useApiList(api.listProfiles);
  return (
    <div className="tab-layout">
      <ProfilesSection profiles={profiles.items} loadError={profiles.error} reload={profiles.reload} />
      <GenerateSection profiles={profiles.items ?? []} />
      <AudiosSection />
    </div>
  );
}
