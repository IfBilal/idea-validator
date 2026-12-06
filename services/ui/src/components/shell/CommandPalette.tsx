import { useQuery } from "@tanstack/react-query";
import { useRouter } from "@tanstack/react-router";
import { CornerDownLeft, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Modal } from "@/components/ui/modal";
import { useIsAuthenticated } from "@/lib/auth";
import { listIdeas } from "@/lib/history";

export interface PaletteAction {
  id: string;
  label: string;
  hint: string;
  run: () => void;
}

const verdictText = (v: string | null) => (v === "INSUFFICIENT_EVIDENCE" ? "not enough evidence" : (v ?? "no verdict yet").toLowerCase());

/**
 * Ctrl/Cmd+K: go to a page, run an action, or open a saved idea by title or verdict.
 * The browser never talks to the knowledge base (hard rule), so evidence cards are reached through an idea's card.
 */
export function CommandPalette({ open, onClose, actions }: { open: boolean; onClose: () => void; actions: PaletteAction[] }) {
  return (
    <Modal open={open} onClose={onClose} title="Command palette" placement="top" hideTitle>
      <PaletteBody onClose={onClose} actions={actions} />
    </Modal>
  );
}

/** Mounted only while the palette is open, so its query and selection start fresh every time. */
function PaletteBody({ onClose, actions }: { onClose: () => void; actions: PaletteAction[] }) {
  const router = useRouter();
  const authed = useIsAuthenticated();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const ideas = useQuery({ queryKey: ["palette-ideas"], queryFn: () => listIdeas(null, 50), staleTime: 15_000, enabled: authed });

  const items = useMemo(() => {
    const q = query.trim().toLowerCase();
    const ideaItems: PaletteAction[] = (ideas.data?.items ?? []).map((i) => ({
      id: `idea-${i.idea_id}`,
      label: i.title,
      hint: `Idea · v${i.latest_version} · ${verdictText(i.latest_verdict)}`,
      run: () => void router.navigate({ to: "/ideas/$ideaId", params: { ideaId: i.idea_id }, search: { v: i.latest_version } }),
    }));
    const all = [...actions, ...ideaItems];
    return q === "" ? all.slice(0, 12) : all.filter((a) => `${a.label} ${a.hint}`.toLowerCase().includes(q)).slice(0, 12);
  }, [actions, ideas.data, query, router]);

  function choose(item: PaletteAction | undefined) {
    if (!item) return;
    onClose();
    item.run();
  }

  return (
    <>
      <div className="flex items-center gap-2 border-b border-[var(--border)] px-3">
        <Search size={16} strokeWidth={1.5} aria-hidden className="text-[var(--muted)]" />
        <input
          data-autofocus
          role="combobox"
          aria-expanded
          aria-controls="palette-list"
          aria-activedescendant={items[active] ? `palette-${items[active]!.id}` : undefined}
          aria-label="Search pages, actions and saved ideas"
          placeholder="Search pages, actions and saved ideas"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setActive(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setActive((a) => Math.min(items.length - 1, a + 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setActive((a) => Math.max(0, a - 1));
            } else if (e.key === "Enter") {
              e.preventDefault();
              choose(items[active]);
            }
          }}
          className="h-11 w-full bg-transparent text-sm outline-none"
        />
      </div>
      <ul id="palette-list" role="listbox" aria-label="Results" className="max-h-80 overflow-y-auto p-1">
        {items.length === 0 && (
          <li role="presentation" className="px-3 py-6 text-center text-sm text-[var(--muted)]">
            {ideas.isPending ? "Searching saved ideas…" : "Nothing matches. Try a page name or part of an idea title."}
          </li>
        )}
        {items.map((item, i) => (
          <li
            key={item.id}
            id={`palette-${item.id}`}
            role="option"
            aria-selected={i === active}
            onMouseMove={() => setActive(i)}
            onClick={() => choose(item)}
            className={`flex cursor-pointer items-center justify-between gap-3 rounded-md px-3 py-2 text-sm ${i === active ? "bg-[var(--panel-2)]" : ""}`}
          >
            <span className="truncate">{item.label}</span>
            <span className="flex shrink-0 items-center gap-2 text-xs text-[var(--muted)]">
              {item.hint}
              {i === active && <CornerDownLeft size={12} strokeWidth={1.5} aria-hidden />}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}
