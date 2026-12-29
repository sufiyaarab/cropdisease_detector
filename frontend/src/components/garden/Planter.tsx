// The pots and beds a plant can sit in, drawn front-on (inline SVG, so they look the same everywhere).
import type { ReactNode } from "react";
import type { Planter as PlanterKind } from "../../api/types";

export const PLANTERS: { value: PlanterKind; label: string }[] = [
  { value: "terracotta", label: "Clay pot" },
  { value: "glazed", label: "Glazed pot" },
  { value: "wooden_box", label: "Wooden box" },
  { value: "raised_bed", label: "Raised bed" },
  { value: "hanging", label: "Hanging basket" },
  { value: "stone", label: "Stone bowl" },
];

const SOIL = "#5a3d2b";

const DRAWINGS: Record<PlanterKind, ReactNode> = {
  terracotta: (
    <>
      <path d="M24 14 H76 L70 58 H30 Z" fill="#c46f45" />
      <path d="M30 58 H70 L71 52 H29 Z" fill="#a95a35" opacity="0.5" />
      <rect x="18" y="6" width="64" height="11" rx="3" fill="#b3603a" />
      <rect x="21" y="6" width="58" height="3" rx="1.5" fill={SOIL} />
      <path d="M34 22 L36 50" stroke="#e08c62" strokeWidth="3" strokeLinecap="round" opacity="0.6" />
    </>
  ),
  glazed: (
    <>
      <path d="M20 10 H80 C80 34 74 58 50 58 C26 58 20 34 20 10 Z" fill="#3f7f8c" />
      <rect x="18" y="6" width="64" height="8" rx="4" fill="#336a75" />
      <rect x="22" y="6" width="56" height="3" rx="1.5" fill={SOIL} />
      <path d="M30 18 C30 34 34 46 42 52" stroke="#9fd0d8" strokeWidth="3" fill="none" strokeLinecap="round" opacity="0.7" />
      <path d="M22 30 H78" stroke="#2c5e68" strokeWidth="2" opacity="0.6" />
    </>
  ),
  wooden_box: (
    <>
      <rect x="14" y="8" width="72" height="50" rx="2" fill="#a5733f" />
      <g stroke="#7d552c" strokeWidth="1.6">
        <path d="M14 25 H86 M14 42 H86" />
      </g>
      <rect x="14" y="8" width="7" height="50" fill="#8b5f33" />
      <rect x="79" y="8" width="7" height="50" fill="#8b5f33" />
      <rect x="17" y="6" width="66" height="4" fill={SOIL} />
      <circle cx="17.5" cy="16" r="1.2" fill="#5f3f20" /><circle cx="82.5" cy="16" r="1.2" fill="#5f3f20" />
    </>
  ),
  raised_bed: (
    <>
      <rect x="4" y="20" width="92" height="38" rx="2" fill="#8a5a2f" />
      <rect x="4" y="20" width="92" height="7" fill="#9e6b3a" />
      <path d="M4 40 H96" stroke="#6e4522" strokeWidth="1.6" />
      <rect x="8" y="14" width="84" height="9" rx="2" fill={SOIL} />
      <g fill="#4a3122"><circle cx="20" cy="17" r="1.4" /><circle cx="48" cy="19" r="1.2" /><circle cx="74" cy="16" r="1.4" /></g>
    </>
  ),
  hanging: (
    <>
      <path d="M22 12 C22 40 34 56 50 56 C66 56 78 40 78 12 Z" fill="#b08a55" />
      <g stroke="#8c6a3c" strokeWidth="1.5" fill="none">
        <path d="M23 22 C38 28 62 28 77 22" />
        <path d="M26 34 C40 40 60 40 74 34" />
        <path d="M33 46 C44 50 56 50 67 46" />
      </g>
      <rect x="20" y="8" width="60" height="7" rx="3.5" fill="#9b7646" />
      <rect x="23" y="8" width="54" height="3" fill={SOIL} />
    </>
  ),
  stone: (
    <>
      <path d="M12 12 H88 C86 40 72 58 50 58 C28 58 14 40 12 12 Z" fill="#9a9d97" />
      <path d="M12 12 H88 C87.6 17 86.8 21 85.5 25 H14.5 C13.2 21 12.4 17 12 12 Z" fill="#a9aca6" />
      <g fill="#868a83"><circle cx="30" cy="36" r="2.2" /><circle cx="62" cy="44" r="1.8" /><circle cx="70" cy="30" r="1.4" /></g>
      <rect x="15" y="9" width="70" height="4" rx="2" fill={SOIL} />
    </>
  ),
};

export function PlanterArt({ kind, width = 100 }: { kind: PlanterKind; width?: number }) {
  return (
    <svg className="planter-art" width={width} height={(width * 60) / 100} viewBox="0 0 100 60" aria-hidden="true"
      focusable="false">
      {DRAWINGS[kind] ?? DRAWINGS.terracotta}
    </svg>
  );
}
