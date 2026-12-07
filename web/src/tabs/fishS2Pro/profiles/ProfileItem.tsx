import type { Profile } from "../../../api/types";
import { es } from "../../../i18n/es";
import { formatClock } from "../../../lib/format";
import { DeleteProfileControl } from "./DeleteProfileControl";
import { TranscriptEditor } from "./TranscriptEditor";

interface ProfileItemProps {
  profile: Profile;
  reviewing: boolean;
  onReviewDone: () => void;
  onChanged: () => Promise<void>;
}

/** One profile: details, transcript editor and delete control. */
export function ProfileItem({ profile, reviewing, onReviewDone, onChanged }: ProfileItemProps) {
  return (
    <li className="item">
      <h3 className="item__title">{profile.name}</h3>
      <dl className="facts">
        <div>
          <dt>{es.profiles.duration}</dt>
          <dd>{profile.duration === null ? es.units.unknown : formatClock(profile.duration)}</dd>
        </div>
        <div>
          <dt>{es.profiles.source}</dt>
          <dd className="break">{profile.source_name ?? es.units.unknown}</dd>
        </div>
      </dl>
      <TranscriptEditor
        profile={profile}
        reviewing={reviewing}
        onReviewDone={onReviewDone}
        onSaved={onChanged}
      />
      <DeleteProfileControl name={profile.name} onDeleted={onChanged} />
    </li>
  );
}
