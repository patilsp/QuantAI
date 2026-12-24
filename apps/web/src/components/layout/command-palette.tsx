"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  Bot,
  CheckSquare,
  Laptop,
  Moon,
  Search,
  Sparkles,
  Sun,
  TrendingUp,
} from "lucide-react";
import type { AgentName } from "@quant-ai/api-contracts";
import { Modal } from "@/components/ui/modal";
import { useTheme, type Theme } from "@/components/providers/theme-provider";
import { useWorkspace } from "@/components/providers/workspace-provider";
import { AGENT_META } from "@/lib/agents";
import { filterCommands, type SearchableCommand } from "@/lib/command-search";
import { visibleNavGroups } from "@/lib/navigation";
import { authMeQuery } from "@/lib/queries";
import { cn } from "@/lib/utils";

interface CommandItem extends SearchableCommand {
  id: string;
  run: () => void;
  hint?: string;
}

export function CommandPalette() {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const {
    instrument,
    setInstrument,
    paletteOpen,
    setPaletteOpen,
    openAssistant,
    requestAgentRun,
  } = useWorkspace();
  const meQuery = useQuery(authMeQuery());
  const role = meQuery.data?.user.role;

  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  // Global Ctrl+K / Cmd+K shortcut
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(!paletteOpen);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [paletteOpen, setPaletteOpen]);

  useEffect(() => {
    if (paletteOpen) {
      setQuery("");
      setActiveIndex(0);
      window.requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [paletteOpen]);

  const commands = useMemo<CommandItem[]>(() => {
    const items: CommandItem[] = [];

    for (const group of visibleNavGroups(role)) {
      for (const nav of group.items) {
        items.push({
          id: `nav:${nav.href}`,
          group: "Navigation",
          label: nav.label,
          keywords: `${group.label} ${(nav.keywords ?? []).join(" ")}`,
          hint: group.label,
          run: () => {
            setPaletteOpen(false);
            router.push(nav.href);
          },
        });
      }
    }

    items.push(
      {
        id: "inst:NIFTY",
        group: "Instrument",
        label: "Switch instrument to NIFTY",
        keywords: "nifty index underlying",
        hint: instrument === "NIFTY" ? "Active" : undefined,
        run: () => {
          setInstrument("NIFTY");
          setPaletteOpen(false);
        },
      },
      {
        id: "inst:BANKNIFTY",
        group: "Instrument",
        label: "Switch instrument to BANKNIFTY",
        keywords: "banknifty bank index underlying",
        hint: instrument === "BANKNIFTY" ? "Active" : undefined,
        run: () => {
          setInstrument("BANKNIFTY");
          setPaletteOpen(false);
        },
      },
    );

    items.push(
      {
        id: "ai:open",
        group: "AI Assistant",
        label: "Open AI Assistant",
        keywords: "assistant panel briefing",
        run: () => {
          setPaletteOpen(false);
          openAssistant("actions");
        },
      },
      {
        id: "ai:approvals",
        group: "AI Assistant",
        label: "View pending human approvals",
        keywords: "approve reject queue",
        run: () => {
          setPaletteOpen(false);
          openAssistant("approvals");
        },
      },
    );

    for (const [agentKey, meta] of Object.entries(AGENT_META) as [
      AgentName,
      { label: string; summary: string },
    ][]) {
      items.push({
        id: `agent:${agentKey}`,
        group: "Run Agent",
        label: `Run ${meta.label} on ${instrument}`,
        keywords: `${meta.summary} agent briefing`,
        run: () => {
          setPaletteOpen(false);
          requestAgentRun(agentKey);
        },
      });
    }

    const themes: { value: Theme; label: string }[] = [
      { value: "light", label: "Theme: Light" },
      { value: "dark", label: "Theme: Dark" },
      { value: "system", label: "Theme: System" },
    ];
    for (const t of themes) {
      items.push({
        id: `theme:${t.value}`,
        group: "Preferences",
        label: t.label,
        keywords: "appearance color mode",
        hint: theme === t.value ? "Active" : undefined,
        run: () => {
          setTheme(t.value);
          setPaletteOpen(false);
        },
      });
    }

    return items;
  }, [
    role,
    instrument,
    theme,
    router,
    setInstrument,
    setPaletteOpen,
    openAssistant,
    requestAgentRun,
    setTheme,
  ]);

  const filtered = useMemo(() => filterCommands(commands, query), [commands, query]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  const grouped = useMemo(() => {
    const map = new Map<string, { item: CommandItem; index: number }[]>();
    filtered.forEach((item, index) => {
      const list = map.get(item.group) ?? [];
      list.push({ item, index });
      map.set(item.group, list);
    });
    return Array.from(map.entries());
  }, [filtered]);

  function onInputKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((prev) => (filtered.length === 0 ? 0 : (prev + 1) % filtered.length));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((prev) =>
        filtered.length === 0 ? 0 : (prev - 1 + filtered.length) % filtered.length,
      );
    } else if (event.key === "Enter" && filtered[activeIndex]) {
      event.preventDefault();
      filtered[activeIndex].run();
    }
  }

  function groupIcon(group: string) {
    if (group === "Instrument") return <TrendingUp className="h-3.5 w-3.5 text-ink-muted" />;
    if (group === "AI Assistant") return <Sparkles className="h-3.5 w-3.5 text-accent-text" />;
    if (group === "Run Agent") return <Bot className="h-3.5 w-3.5 text-ink-muted" />;
    if (group === "Preferences") {
      if (theme === "light") return <Sun className="h-3.5 w-3.5 text-ink-muted" />;
      if (theme === "dark") return <Moon className="h-3.5 w-3.5 text-ink-muted" />;
      return <Laptop className="h-3.5 w-3.5 text-ink-muted" />;
    }
    return <CheckSquare className="h-3.5 w-3.5 text-ink-muted" />;
  }

  return (
    <Modal
      open={paletteOpen}
      onClose={() => setPaletteOpen(false)}
      label="Command palette"
      side="center"
    >
      <div className="flex flex-col">
        <div className="flex items-center gap-2 border-b border-line px-3.5 py-2.5">
          <Search aria-hidden="true" className="h-4 w-4 shrink-0 text-ink-muted" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onInputKeyDown}
            placeholder="Jump to page, switch instrument, or run an agent..."
            aria-label="Search commands"
            className="w-full bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
          />
          <kbd className="rounded border border-line px-1.5 py-0.5 text-[11px] text-ink-muted">
            Esc
          </kbd>
        </div>

        <div
          role="listbox"
          aria-label="Available commands"
          className="max-h-[52vh] overflow-y-auto p-1.5"
        >
          {grouped.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-ink-muted">
              No matching commands.
            </p>
          ) : (
            grouped.map(([groupName, entries]) => (
              <div key={groupName} className="mb-2 last:mb-0">
                <div className="px-2.5 py-1 text-[11px] font-medium text-ink-muted">
                  {groupName}
                </div>
                {entries.map(({ item, index }) => {
                  const selected = index === activeIndex;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      role="option"
                      aria-selected={selected}
                      onMouseEnter={() => setActiveIndex(index)}
                      onClick={item.run}
                      className={cn(
                        "flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-sm transition-colors",
                        selected ? "bg-selected text-ink" : "text-ink-2 hover:bg-hover hover:text-ink",
                      )}
                    >
                      <span className="flex min-w-0 items-center gap-2 truncate">
                        {groupIcon(groupName)}
                        <span className="truncate">{item.label}</span>
                      </span>
                      {item.hint ? (
                        <span className="shrink-0 text-xs text-ink-muted">{item.hint}</span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>
      </div>
    </Modal>
  );
}
