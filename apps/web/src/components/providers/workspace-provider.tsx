"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import type { AgentName } from "@quant-ai/api-contracts";
import { resolveNav } from "@/lib/navigation";

export type WorkspaceInstrument = "NIFTY" | "BANKNIFTY";
export type AssistantTab = "actions" | "runs" | "approvals";

/** Typed description of what the user is currently looking at, published by pages. */
export type AssistantSelection =
  | { kind: "option_chain"; underlying: WorkspaceInstrument; expiry: string | null }
  | { kind: "research_item"; id: string; title: string }
  | { kind: "paper_position"; id: string; label: string };

export interface AssistantContext {
  route: string;
  pageLabel: string;
  instrument: WorkspaceInstrument;
  selection: AssistantSelection | null;
}

interface AgentIntent {
  agent: AgentName;
  nonce: number;
}

interface WorkspaceValue {
  instrument: WorkspaceInstrument;
  setInstrument: (instrument: WorkspaceInstrument) => void;
  context: AssistantContext;
  setSelection: (selection: AssistantSelection | null) => void;

  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  mobileNavOpen: boolean;
  setMobileNavOpen: (open: boolean) => void;
  paletteOpen: boolean;
  setPaletteOpen: (open: boolean) => void;

  assistantOpen: boolean;
  assistantEverOpened: boolean;
  assistantTab: AssistantTab;
  setAssistantTab: (tab: AssistantTab) => void;
  openAssistant: (tab?: AssistantTab) => void;
  closeAssistant: () => void;
  toggleAssistant: () => void;
  /** Ask the assistant to run an agent through the existing validated run workflow. */
  requestAgentRun: (agent: AgentName) => void;
  agentIntent: AgentIntent | null;
  clearAgentIntent: () => void;
}

const WorkspaceContext = createContext<WorkspaceValue | null>(null);

const INSTRUMENT_KEY = "quantai-instrument";
const SIDEBAR_KEY = "quantai-sidebar-collapsed";
const ASSISTANT_KEY = "quantai-assistant-open";
const DESKTOP_QUERY = "(min-width: 1024px)";

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [instrument, setInstrumentState] = useState<WorkspaceInstrument>("NIFTY");
  const [selection, setSelection] = useState<AssistantSelection | null>(null);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantEverOpened, setAssistantEverOpened] = useState(false);
  const [assistantTab, setAssistantTab] = useState<AssistantTab>("actions");
  const [agentIntent, setAgentIntent] = useState<AgentIntent | null>(null);

  // Restore explicit preferences. The assistant only re-opens on desktop, never on small screens.
  useEffect(() => {
    const storedInstrument = window.localStorage.getItem(INSTRUMENT_KEY);
    if (storedInstrument === "NIFTY" || storedInstrument === "BANKNIFTY") setInstrumentState(storedInstrument);
    setSidebarCollapsed(window.localStorage.getItem(SIDEBAR_KEY) === "1");
    if (window.localStorage.getItem(ASSISTANT_KEY) === "1" && window.matchMedia(DESKTOP_QUERY).matches) {
      setAssistantOpen(true);
      setAssistantEverOpened(true);
    }
  }, []);

  // Close transient layers on navigation.
  useEffect(() => {
    setMobileNavOpen(false);
    setPaletteOpen(false);
  }, [pathname]);

  const setInstrument = useCallback((next: WorkspaceInstrument) => {
    window.localStorage.setItem(INSTRUMENT_KEY, next);
    setInstrumentState(next);
  }, []);

  const toggleSidebar = useCallback(() => {
    setSidebarCollapsed((current) => {
      window.localStorage.setItem(SIDEBAR_KEY, current ? "0" : "1");
      return !current;
    });
  }, []);

  const openAssistant = useCallback((tab?: AssistantTab) => {
    if (tab) setAssistantTab(tab);
    setAssistantOpen(true);
    setAssistantEverOpened(true);
    window.localStorage.setItem(ASSISTANT_KEY, "1");
  }, []);

  const closeAssistant = useCallback(() => {
    setAssistantOpen(false);
    window.localStorage.setItem(ASSISTANT_KEY, "0");
  }, []);

  const toggleAssistant = useCallback(() => {
    setAssistantOpen((current) => {
      const next = !current;
      window.localStorage.setItem(ASSISTANT_KEY, next ? "1" : "0");
      if (next) setAssistantEverOpened(true);
      return next;
    });
  }, []);

  const requestAgentRun = useCallback(
    (agent: AgentName) => {
      setAgentIntent({ agent, nonce: Date.now() });
      openAssistant("actions");
    },
    [openAssistant],
  );

  const clearAgentIntent = useCallback(() => setAgentIntent(null), []);

  const context = useMemo<AssistantContext>(() => {
    const { item } = resolveNav(pathname);
    return { route: pathname, pageLabel: item?.label ?? "Workspace", instrument, selection };
  }, [pathname, instrument, selection]);

  const value = useMemo<WorkspaceValue>(
    () => ({
      instrument,
      setInstrument,
      context,
      setSelection,
      sidebarCollapsed,
      toggleSidebar,
      mobileNavOpen,
      setMobileNavOpen,
      paletteOpen,
      setPaletteOpen,
      assistantOpen,
      assistantEverOpened,
      assistantTab,
      setAssistantTab,
      openAssistant,
      closeAssistant,
      toggleAssistant,
      requestAgentRun,
      agentIntent,
      clearAgentIntent,
    }),
    [
      instrument,
      setInstrument,
      context,
      sidebarCollapsed,
      toggleSidebar,
      mobileNavOpen,
      paletteOpen,
      assistantOpen,
      assistantEverOpened,
      assistantTab,
      openAssistant,
      closeAssistant,
      toggleAssistant,
      requestAgentRun,
      agentIntent,
      clearAgentIntent,
    ],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceValue {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error("useWorkspace must be used within WorkspaceProvider");
  return context;
}

/**
 * Publish the page's current selection to the assistant. Callers must memoise `selection`
 * (useMemo on primitive fields) so the effect only re-runs when the selection really changes.
 */
export function usePublishSelection(selection: AssistantSelection | null): void {
  const { setSelection } = useWorkspace();
  useEffect(() => {
    setSelection(selection);
    return () => setSelection(null);
  }, [selection, setSelection]);
}
