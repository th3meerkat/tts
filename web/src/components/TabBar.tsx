import type { TabDefinition } from "../tabs/registry";

interface TabBarProps {
  tabs: readonly TabDefinition[];
  selectedId: string;
  onSelect: (id: string) => void;
  label: string;
}

/** Renders the tab list; tab and panel ids follow `tab-<id>` / `panel-<id>`. */
export function TabBar({ tabs, selectedId, onSelect, label }: TabBarProps) {
  return (
    <div role="tablist" aria-label={label} className="tab-bar">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          id={`tab-${tab.id}`}
          type="button"
          role="tab"
          aria-selected={tab.id === selectedId}
          aria-controls={`panel-${tab.id}`}
          className="tab-bar__tab"
          onClick={() => onSelect(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
