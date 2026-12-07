import { useState } from "react";
import type { Profile } from "../../../api/types";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es } from "../../../i18n/es";
import { useJobFinished } from "../../../jobs/JobsContext";
import { CreateProfileForm } from "./CreateProfileForm";
import { ProfileItem } from "./ProfileItem";

interface ProfilesSectionProps {
  profiles: Profile[] | null;
  loadError: unknown;
  reload: () => Promise<void>;
}

const HEADING_ID = "profiles-heading";

/** Lists profiles (edit transcript, delete) and hosts the create form. */
export function ProfilesSection({ profiles, loadError, reload }: ProfilesSectionProps) {
  const [reviewName, setReviewName] = useState<string | null>(null);

  useJobFinished((job) => {
    void reload();
    if (job.status === "done") setReviewName((job.result as Profile | null)?.name ?? null);
  }, "create_profile");

  return (
    <section className="panel" aria-labelledby={HEADING_ID}>
      <h2 id={HEADING_ID}>{es.profiles.heading}</h2>
      <ErrorMessage error={loadError} />
      {profiles === null ? (
        <p className="muted">{es.profiles.loading}</p>
      ) : profiles.length === 0 ? (
        <p className="muted">{es.profiles.empty}</p>
      ) : (
        <ul className="item-list">
          {profiles.map((profile) => (
            <ProfileItem
              key={profile.name}
              profile={profile}
              reviewing={profile.name === reviewName}
              onReviewDone={() => setReviewName(null)}
              onChanged={reload}
            />
          ))}
        </ul>
      )}
      <CreateProfileForm />
    </section>
  );
}
