// Drawn plant icons for the plant picker and outbreak alerts. They are part of the app (inline SVG),
// so they look the same on every phone and computer, unlike emoji, which some systems can't show.
import type { ReactNode } from "react";
import type { Crop } from "../api/types";

const LEAF = "#4f9a3c";
const LEAF_DARK = "#2f6b3a";
const GOLD = "#d9a52b";
const GOLD_DARK = "#a8781a";
const POT = "#c46f45";
const POT_DARK = "#9c5434";
const SOIL = "#5a3d2b";

function Pot() {
  return (
    <>
      <rect x="11" y="33" width="26" height="4" rx="1.5" fill={POT_DARK} />
      <path d="M13 37 H35 L32.5 46 H15.5 Z" fill={POT} />
      <rect x="13.5" y="33" width="21" height="1.6" fill={SOIL} />
    </>
  );
}

/** A grain stalk with two leaves. The children draw the head at the top. */
function Stalk({ children }: { children: ReactNode }) {
  return (
    <>
      <path d="M24 46 C24 36 24 26 24 16" stroke={LEAF_DARK} strokeWidth="2" fill="none" strokeLinecap="round" />
      <path d="M24 38 C18 34 14 35 10 31 C16 31 20 32 24 36" fill={LEAF} />
      <path d="M24 33 C30 29 34 30 38 26 C32 26 28 27 24 31" fill={LEAF} />
      {children}
    </>
  );
}

const ICONS: Record<Crop, ReactNode> = {
  tomato: (
    <>
      <circle cx="24" cy="28" r="15" fill="#e2412f" />
      <ellipse cx="18" cy="23" rx="4" ry="2.5" fill="#f2806f" opacity="0.8" />
      <path d="M24 13 L26.5 18 L32 16.5 L28.5 20.5 L32 24 L26.5 22.5 L24 26 L21.5 22.5 L16 24 L19.5 20.5 L16 16.5 L21.5 18 Z" fill={LEAF} />
      <path d="M24 16 C24 12 25 9 27 7" stroke={LEAF_DARK} strokeWidth="2" fill="none" strokeLinecap="round" />
    </>
  ),
  apple: (
    <>
      <path d="M24 16 C19 12 9 13 9 25 C9 36 16 45 21 45 C23 45 23 44 24 44 C25 44 25 45 27 45 C32 45 39 36 39 25 C39 13 29 12 24 16 Z" fill="#d93a32" />
      <ellipse cx="16" cy="23" rx="3" ry="4.5" fill="#f07a6c" opacity="0.7" />
      <path d="M24 17 C24 12 25 9 26 6" stroke="#6b4a2b" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      <path d="M26 10 C29 5 35 5 38 7 C35 11 30 12 26 10 Z" fill={LEAF} />
    </>
  ),
  corn: (
    <>
      <path d="M24 6 C31 6 33 16 33 26 C33 36 29 42 24 42 C19 42 15 36 15 26 C15 16 17 6 24 6 Z" fill="#f2c230" />
      <g stroke="#d49a12" strokeWidth="1.2">
        <path d="M17 16 H31 M16 21 H32 M15.5 26 H32.5 M16 31 H32 M17 36 H31" />
        <path d="M20 8 C19 20 19 32 20 41 M24 6 V42 M28 8 C29 20 29 32 28 41" fill="none" />
      </g>
      <path d="M24 46 C14 42 10 32 11 20 C15 28 19 34 24 38 Z" fill={LEAF} />
      <path d="M24 46 C34 42 38 32 37 20 C33 28 29 34 24 38 Z" fill={LEAF_DARK} />
    </>
  ),
  wheat: (
    <Stalk>
      {[7, 12, 17, 22].map((y) => (
        <g key={y}>
          <ellipse cx="20.8" cy={y} rx="3.3" ry="4.6" transform={`rotate(-30 20.8 ${y})`} fill={GOLD} />
          <ellipse cx="27.2" cy={y} rx="3.3" ry="4.6" transform={`rotate(30 27.2 ${y})`} fill={GOLD} />
        </g>
      ))}
      <ellipse cx="24" cy="4" rx="2.8" ry="3.8" fill={GOLD} />
    </Stalk>
  ),
  barley: (
    <Stalk>
      <g stroke={GOLD_DARK} strokeWidth="0.9" strokeLinecap="round">
        {[9, 13, 17, 21].map((y) => (
          <g key={y}>
            <path d={`M21 ${y} L13 ${y - 8}`} />
            <path d={`M27 ${y} L35 ${y - 8}`} />
          </g>
        ))}
        <path d="M24 6 L24 1" />
      </g>
      {[9, 13, 17, 21].map((y) => (
        <g key={y}>
          <ellipse cx="22" cy={y + 1} rx="2.1" ry="3.2" transform={`rotate(-22 22 ${y + 1})`} fill={GOLD} />
          <ellipse cx="26" cy={y + 1} rx="2.1" ry="3.2" transform={`rotate(22 26 ${y + 1})`} fill={GOLD} />
        </g>
      ))}
      <ellipse cx="24" cy="7" rx="1.9" ry="3" fill={GOLD} />
    </Stalk>
  ),
  oats: (
    <Stalk>
      <g stroke={GOLD_DARK} strokeWidth="1" fill="none" strokeLinecap="round">
        <path d="M24 16 C20 12 16 12 14 15" />
        <path d="M24 16 C28 12 32 12 34 15" />
        <path d="M24 10 C21 7 18 7 16 9" />
        <path d="M24 10 C27 7 30 7 32 9" />
        <path d="M24 16 V5" />
      </g>
      {[[14, 18], [34, 18], [16, 12], [32, 12], [24, 7.5], [19.5, 15.5], [28.5, 15.5]].map(([x, y]) => (
        <ellipse key={`${x}-${y}`} cx={x} cy={y} rx="1.9" ry="3.4" fill={GOLD} />
      ))}
    </Stalk>
  ),
  soybean: (
    <>
      <path d="M8 34 C8 24 18 14 30 11 C36 9.5 41 11 40 16 C39 22 30 32 18 37 C12 39.5 8 38.5 8 34 Z" fill="#8bbf4a" />
      <path d="M8 34 C8 24 18 14 30 11 C36 9.5 41 11 40 16" stroke="#5f8f2d" strokeWidth="1.5" fill="none" />
      <circle cx="16" cy="30" r="4.2" fill="#a9d468" />
      <circle cx="24.5" cy="23" r="4.2" fill="#a9d468" />
      <circle cx="32.5" cy="16.5" r="3.8" fill="#a9d468" />
      <path d="M40 15 C43 13 44 10 43 7" stroke="#5f8f2d" strokeWidth="1.6" fill="none" strokeLinecap="round" />
    </>
  ),
  canola: (
    <>
      <path d="M24 46 V28" stroke={LEAF_DARK} strokeWidth="2" strokeLinecap="round" />
      <path d="M24 40 C18 39 14 35 13 31 C18 31 22 34 24 38 Z" fill={LEAF} />
      {[0, 90, 180, 270].map((angle) => (
        <ellipse key={angle} cx="24" cy="12" rx="6" ry="7.5" transform={`rotate(${angle} 24 19)`} fill="#f5cf1f" />
      ))}
      <circle cx="24" cy="19" r="3.6" fill="#e39a12" />
    </>
  ),
  money_tree: (
    <>
      <Pot />
      <path d="M22 33 C21 27 23 23 24 18 M26 33 C27 27 25 23 24 18" stroke="#7a5534" strokeWidth="2" fill="none" />
      {[[24, 9], [14, 15], [34, 15], [17, 24], [31, 24]].map(([x, y]) => (
        <g key={`${x}-${y}`}>
          {[-50, -25, 0, 25, 50].map((a) => (
            <ellipse key={a} cx={x} cy={y - 3} rx="1.9" ry="4" transform={`rotate(${a} ${x} ${y + 1})`} fill={LEAF} />
          ))}
        </g>
      ))}
    </>
  ),
  snake_plant: (
    <>
      <Pot />
      <path d="M17 34 C14 24 13 15 15 6 C18 14 20 24 21 34 Z" fill={LEAF_DARK} />
      <path d="M22 34 C21 22 22 11 25 3 C27 12 27 23 26 34 Z" fill={LEAF} />
      <path d="M27 34 C29 25 31 17 35 10 C35 19 33 27 31 34 Z" fill={LEAF_DARK} />
      <g stroke="#c9d66a" strokeWidth="1" fill="none">
        <path d="M15.5 10 C16.5 18 18.5 26 20.2 33" />
        <path d="M24.8 5 C24 15 24 25 24.5 33" />
        <path d="M34 13 C32 20 30.5 27 29.5 33" />
      </g>
    </>
  ),
  rattlesnake_plant: (
    <>
      <path d="M24 46 V36" stroke={LEAF_DARK} strokeWidth="2" strokeLinecap="round" />
      <path d="M24 38 C16 34 13 26 15 17 C16.5 10 20 5 24 2 C28 5 31.5 10 33 17 C35 26 32 34 24 38 Z" fill="#9cc96b" />
      <path d="M24 38 C16 34 13 26 15 17 C16.5 10 20 5 24 2 C28 5 31.5 10 33 17 C35 26 32 34 24 38 Z" fill="none" stroke="#4d7a2a" strokeWidth="1.4" />
      <path d="M24 37 V4" stroke="#4d7a2a" strokeWidth="1.2" />
      {[9, 15, 21, 27].map((y) => (
        <g key={y} fill="#3e6625">
          <ellipse cx="19" cy={y + 2} rx="2.6" ry="1.5" transform={`rotate(25 19 ${y + 2})`} />
          <ellipse cx="29" cy={y + 2} rx="2.6" ry="1.5" transform={`rotate(-25 29 ${y + 2})`} />
        </g>
      ))}
    </>
  ),
  succulent: (
    <>
      <Pot />
      {[-70, -35, 0, 35, 70].map((a) => (
        <ellipse key={`o${a}`} cx="24" cy="23" rx="4.5" ry="10" transform={`rotate(${a} 24 32)`} fill="#7fb5a0" />
      ))}
      {[-45, -15, 15, 45].map((a) => (
        <ellipse key={`i${a}`} cx="24" cy="25" rx="3.6" ry="7.5" transform={`rotate(${a} 24 32)`} fill="#9fd0bb" />
      ))}
      <ellipse cx="24" cy="27" rx="3" ry="5.5" fill="#bfe3d3" />
    </>
  ),
};

/** A sprout, for any plant without its own drawing. */
const FALLBACK: ReactNode = (
  <>
    <path d="M24 44 V24" stroke={LEAF_DARK} strokeWidth="2.4" strokeLinecap="round" />
    <path d="M24 28 C16 28 10 22 9 14 C17 14 23 19 24 26 Z" fill={LEAF} />
    <path d="M24 24 C25 15 31 9 39 9 C38 17 32 23 24 24 Z" fill={LEAF_DARK} />
  </>
);

/** Drawings that come with their own pot (the garden draws its own planter, so it hides theirs). */
const POTTED = new Set<Crop>(["money_tree", "snake_plant", "succulent"]);

/** bare: leaves out the drawing's own pot, for the garden where the plant sits in a chosen planter. */
export function PlantIcon({ crop, size = 40, bare = false }: { crop: Crop; size?: number; bare?: boolean }) {
  const trim = bare && POTTED.has(crop);
  return (
    <svg className="plant-icon" width={size} height={trim ? (size * 34) / 48 : size}
      viewBox={trim ? "0 0 48 34" : "0 0 48 48"} aria-hidden="true" focusable="false">
      {ICONS[crop] ?? FALLBACK}
    </svg>
  );
}
