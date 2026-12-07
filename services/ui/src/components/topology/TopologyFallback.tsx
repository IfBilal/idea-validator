import { SAMPLE_DIMENSIONS, SOURCES, type Dim } from "./data";

/** Static diagram of the same pipeline: used for reduced motion, no WebGL, and tests. Selecting a node works the same way. */
export function TopologyFallback({ selected, onSelect }: { selected: Dim | null; onSelect: (d: Dim) => void }) {
  return (
    <svg viewBox="0 0 640 300" role="img" aria-label="Pipeline: three evidence sources feed six scored dimensions, which feed the deterministic verdict engine" className="h-full w-full">
      {SOURCES.map((s, i) => (
        <g key={s.id}>
          <rect x="16" y={60 + i * 70} width="116" height="40" rx="6" fill="var(--panel-2)" stroke="var(--border-input)" />
          <text x="74" y={85 + i * 70} textAnchor="middle" fill="var(--fg)" fontSize="12" fontFamily="var(--font-mono)">
            {s.label}
          </text>
          <path d={`M132 ${80 + i * 70} H210`} stroke="var(--accent)" strokeWidth="1.5" />
        </g>
      ))}
      {SAMPLE_DIMENSIONS.map((d, i) => {
        const y = 22 + i * 46;
        const on = selected === d.id;
        return (
          <g
            key={d.id}
            transform={`translate(210 ${y})`}
            role="button"
            tabIndex={0}
            aria-pressed={on}
            aria-label={`${d.label}: ${d.score === null ? "not scored" : `score ${d.score}`}`}
            onClick={() => onSelect(d.id)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelect(d.id);
              }
            }}
            style={{ cursor: "pointer" }}
          >
            <rect
              width="140"
              height="34"
              rx="6"
              fill={on ? "var(--accent)" : "var(--panel-2)"}
              stroke={d.score === null ? "var(--border-input)" : "var(--accent)"}
              strokeDasharray={d.score === null ? "4 3" : undefined}
            />
            <text x="70" y="21" textAnchor="middle" fontSize="11" fontFamily="var(--font-mono)" fill={on ? "var(--accent-fg)" : "var(--fg)"}>
              {d.label} {d.score === null ? "not scored" : d.score}
            </text>
            <path d={`M140 17 L${280 - 0} ${150 - y}`} stroke="var(--border-input)" />
          </g>
        );
      })}
      <g transform="translate(500 120)">
        <path d="M30 0 L60 30 L30 60 L0 30 Z" fill="var(--panel-2)" stroke="var(--fg)" strokeWidth="1.5" />
        <text x="30" y="34" textAnchor="middle" fontSize="10" fontFamily="var(--font-mono)" fill="var(--fg)">
          m11
        </text>
        <text x="30" y="82" textAnchor="middle" fontSize="11" fontFamily="var(--font-mono)" fill="var(--muted)">
          GO · PIVOT
        </text>
        <text x="30" y="96" textAnchor="middle" fontSize="11" fontFamily="var(--font-mono)" fill="var(--muted)">
          NO-GO · NOT ENOUGH
        </text>
      </g>
    </svg>
  );
}
