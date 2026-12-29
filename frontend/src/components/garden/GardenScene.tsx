// The illustrated garden behind the plants: sky, horizon, ground and the decorations the owner picked.
// Everything is drawn with SVG and CSS (no images to load), and colours come from the theme class.
import type { ReactNode } from "react";
import type { Decoration, GardenGround, GardenTheme } from "../../api/types";
import "./garden.css";

export const THEMES: { value: GardenTheme; label: string }[] = [
  { value: "meadow", label: "Meadow" },
  { value: "sunset", label: "Sunset" },
  { value: "night", label: "Night" },
  { value: "greenhouse", label: "Greenhouse" },
  { value: "zen", label: "Zen" },
];

export const GROUNDS: { value: GardenGround; label: string }[] = [
  { value: "grass", label: "Grass" },
  { value: "soil", label: "Soil" },
  { value: "stone", label: "Paving" },
  { value: "sand", label: "Raked sand" },
];

export const DECORATIONS: { value: Decoration; label: string }[] = [
  { value: "fence", label: "Fence" },
  { value: "flowers", label: "Flower border" },
  { value: "butterflies", label: "Butterflies" },
  { value: "lanterns", label: "String lights" },
  { value: "pond", label: "Pond" },
  { value: "birdhouse", label: "Birdhouse" },
  { value: "stepping_stones", label: "Stepping stones" },
];

function SunOrMoon({ theme }: { theme: GardenTheme }) {
  if (theme === "night") {
    return (
      <svg className="sky-body" viewBox="0 0 40 40" aria-hidden="true">
        <circle cx="20" cy="20" r="13" fill="#f3efd6" />
        <circle cx="26" cy="16" r="11" fill="var(--sky-top)" />
      </svg>
    );
  }
  const colour = theme === "sunset" ? "#f08a4b" : "#ffd25a";
  return (
    <svg className="sky-body" viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="12" fill={colour} />
      {theme !== "sunset" && <circle cx="20" cy="20" r="17" fill={colour} opacity="0.25" />}
    </svg>
  );
}

function Fence() {
  const posts = Array.from({ length: 15 }, (_, i) => i * 28);
  return (
    <svg className="deco-fence" viewBox="0 0 420 40" preserveAspectRatio="none" aria-hidden="true">
      <rect x="0" y="14" width="420" height="4" fill="var(--fence-dark)" />
      <rect x="0" y="27" width="420" height="4" fill="var(--fence-dark)" />
      {posts.map((x) => <path key={x} d={`M${x + 4} 40 V8 L${x + 10} 2 L${x + 16} 8 V40 Z`} fill="var(--fence)" />)}
    </svg>
  );
}

function Birdhouse() {
  return (
    <svg className="deco-birdhouse" viewBox="0 0 40 70" aria-hidden="true">
      <rect x="18" y="30" width="4" height="40" fill="#7a5534" />
      <path d="M8 18 L20 6 L32 18 Z" fill="#b3261e" />
      <rect x="10" y="18" width="20" height="16" fill="#e3b778" />
      <circle cx="20" cy="25" r="3.5" fill="#4a3122" />
    </svg>
  );
}

function Pond() {
  return (
    <svg className="deco-pond" viewBox="0 0 120 34" aria-hidden="true">
      <ellipse cx="60" cy="18" rx="58" ry="15" fill="#7e9a8a" />
      <ellipse cx="60" cy="17" rx="52" ry="12" fill="#5fa6c2" />
      <path d="M36 15 C44 13 52 13 58 15 M68 21 C76 19 84 19 90 21" stroke="#bfe2ef" strokeWidth="1.6" fill="none" />
      <ellipse cx="84" cy="13" rx="7" ry="3" fill="#4f9a3c" />
      <circle cx="86" cy="12" r="1.8" fill="#f2a7c3" />
    </svg>
  );
}

function Lanterns() {
  const bulbs = [30, 85, 140, 195, 250, 305, 360];
  return (
    <svg className="deco-lanterns" viewBox="0 0 400 40" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 4 Q100 30 200 10 T400 6" stroke="#4a4a40" strokeWidth="1.5" fill="none" />
      {bulbs.map((x, i) => {
        const y = 8 + Math.sin((x / 400) * Math.PI * 2) * 6 + 10;
        return (
          <g key={x}>
            <circle cx={x} cy={y} r="9" fill="var(--bulb-glow)" />
            <circle cx={x} cy={y} r="4" fill={i % 2 ? "#ffd27a" : "#ffe6a8"} />
          </g>
        );
      })}
    </svg>
  );
}

function Butterflies() {
  const wing = (colour: string) => (
    <>
      <ellipse cx="-5" cy="-3" rx="6" ry="4.5" fill={colour} />
      <ellipse cx="5" cy="-3" rx="6" ry="4.5" fill={colour} />
      <ellipse cx="-4" cy="4" rx="4" ry="3" fill={colour} opacity="0.85" />
      <ellipse cx="4" cy="4" rx="4" ry="3" fill={colour} opacity="0.85" />
      <rect x="-0.8" y="-6" width="1.6" height="12" rx="0.8" fill="#3b2d23" />
    </>
  );
  return (
    <>
      <svg className="deco-butterfly b1" viewBox="-12 -10 24 20" aria-hidden="true"><g className="wings">{wing("#f2a33a")}</g></svg>
      <svg className="deco-butterfly b2" viewBox="-12 -10 24 20" aria-hidden="true"><g className="wings">{wing("#9c7ad6")}</g></svg>
    </>
  );
}

function FlowerBorder() {
  const flowers = Array.from({ length: 18 }, (_, i) => i);
  const colours = ["#f2a7c3", "#ffd25a", "#ffffff", "#e9683c", "#b9a3f0"];
  return (
    <svg className="deco-flowers" viewBox="0 0 360 26" preserveAspectRatio="none" aria-hidden="true">
      <rect x="0" y="16" width="360" height="10" fill="var(--border-leaf)" />
      {flowers.map((i) => {
        const x = 10 + i * 20;
        const c = colours[i % colours.length];
        return (
          <g key={i}>
            <path d={`M${x} 22 V12`} stroke="#3f7a32" strokeWidth="1.5" />
            {[0, 72, 144, 216, 288].map((a) => (
              <ellipse key={a} cx={x} cy={8} rx="2.6" ry="4" fill={c} transform={`rotate(${a} ${x} 11)`} />
            ))}
            <circle cx={x} cy={11} r="2" fill="#e39a12" />
          </g>
        );
      })}
    </svg>
  );
}

function SteppingStones() {
  return (
    <div className="deco-stones" aria-hidden="true">
      {Array.from({ length: 6 }, (_, i) => <span key={i} />)}
    </div>
  );
}

export function GardenScene({ theme, ground, decorations, name, toolbar, children }: {
  theme: GardenTheme;
  ground: GardenGround;
  decorations: Decoration[];
  name: string;
  toolbar?: ReactNode;
  children: ReactNode;
}) {
  const has = (d: Decoration) => decorations.includes(d);
  return (
    <section className={`garden theme-${theme} ground-${ground}`} aria-label={name || "My garden"}>
      <div className="garden-sky">
        <SunOrMoon theme={theme} />
        {theme === "night" && <div className="stars" aria-hidden="true" />}
        {(theme === "meadow" || theme === "sunset") && (
          <div className="clouds" aria-hidden="true"><span /><span /></div>
        )}
        {theme === "greenhouse" && <div className="glass" aria-hidden="true" />}
        {has("lanterns") && <Lanterns />}
        {has("butterflies") && <Butterflies />}
        <div className="garden-sign">
          <span>{name || "My garden"}</span>
        </div>
        {toolbar && <div className="garden-toolbar">{toolbar}</div>}
        <svg className="hills" viewBox="0 0 400 60" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 40 C60 10 120 14 180 34 C240 54 300 8 400 26 V60 H0 Z" fill="var(--hill-far)" />
          <path d="M0 50 C80 30 150 40 220 50 C290 60 340 36 400 44 V60 H0 Z" fill="var(--hill-near)" />
        </svg>
        <div className="horizon">
          {has("birdhouse") && <Birdhouse />}
          {has("fence") && <Fence />}
          {has("pond") && <Pond />}
        </div>
      </div>
      <div className="garden-ground">
        {children}
        {has("stepping_stones") && <SteppingStones />}
        {has("flowers") && <FlowerBorder />}
      </div>
    </section>
  );
}
