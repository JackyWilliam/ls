// Small line icons drawn inline, so the page needs no icon font.

const base = { width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
  strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true };

export const ArrowUp = () => <svg {...base}><path d="M12 19V5M5 12l7-7 7 7" /></svg>;
export const Plus = () => <svg {...base} width={16} height={16}><path d="M12 5v14M5 12h14" /></svg>;
export const Close = () => <svg {...base}><path d="M6 6l12 12M18 6L6 18" /></svg>;
export const External = () => (
  <svg {...base} width={13} height={13}><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
);
export const Compose = () => (
  <svg {...base} width={16} height={16}><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
);
export const Check = () => <svg {...base} width={14} height={14} strokeWidth={2.5}><path d="M5 12l5 5L20 7" /></svg>;
export const Copy = () => (
  <svg {...base} width={14} height={14}><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V5a1 1 0 0 1 1-1h10" /></svg>
);
