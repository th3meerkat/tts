import { StatusStrip } from "./components/StatusStrip";
import { TabBar } from "./components/TabBar";
import { useHashTab } from "./hooks/useHashTab";
import { es } from "./i18n/es";
import { JobsProvider } from "./jobs/JobsContext";
import { TABS } from "./tabs/registry";

const TAB_IDS = TABS.map((tab) => tab.id);
const [DEFAULT_TAB] = TABS;

/** App shell: title, status strip, tab bar and the selected tab panel. */
export default function App() {
  const [selectedId, select] = useHashTab(TAB_IDS, DEFAULT_TAB?.id ?? "");
  const selected = TABS.find((tab) => tab.id === selectedId);
  const Panel = selected?.component;

  return (
    <JobsProvider>
      <header className="app-header">
        <h1 className="app-header__title">{es.app.title}</h1>
        <StatusStrip />
        <TabBar tabs={TABS} selectedId={selectedId} onSelect={select} label={es.app.tabsLabel} />
      </header>
      <main
        id={`panel-${selectedId}`}
        role="tabpanel"
        aria-labelledby={`tab-${selectedId}`}
        className="app-main"
      >
        {Panel ? <Panel /> : null}
      </main>
    </JobsProvider>
  );
}
