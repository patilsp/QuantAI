export interface SearchableCommand {
  group: string;
  label: string;
  keywords?: string;
}

/** Every whitespace-separated token must appear somewhere in the label, group, or keywords. */
export function filterCommands<T extends SearchableCommand>(commands: readonly T[], query: string): T[] {
  const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return [...commands];
  return commands.filter((command) => {
    const haystack = `${command.label} ${command.group} ${command.keywords ?? ""}`.toLowerCase();
    return tokens.every((token) => haystack.includes(token));
  });
}
