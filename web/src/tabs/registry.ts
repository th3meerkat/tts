import type { ComponentType } from "react";
import { FishS2ProTab } from "./fishS2Pro/FishS2ProTab";

/** A tab of the app shell: adding a model tab is one entry in TABS. */
export interface TabDefinition {
  id: string;
  label: string;
  component: ComponentType;
}

export const TABS: readonly TabDefinition[] = [
  { id: "fish-s2-pro", label: "Fish Audio S2-Pro", component: FishS2ProTab },
];
