/** The mark: two evidence streams converging on a verdict core. Same geometry as public/favicon.svg. */
export function Logo({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden focusable="false">
      <path d="M8 9 L16 15 L24 9 M16 15 V24" fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinecap="square" />
      <rect x="13.4" y="12.4" width="5.2" height="5.2" transform="rotate(45 16 15)" fill="var(--bg)" stroke="var(--fg)" strokeWidth="1.5" />
      <circle cx="8" cy="9" r="1.7" fill="var(--fg)" />
      <circle cx="24" cy="9" r="1.7" fill="var(--fg)" />
      <circle cx="16" cy="24" r="1.7" fill="var(--go)" />
    </svg>
  );
}
