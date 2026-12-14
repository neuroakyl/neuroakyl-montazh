// Стеклянный интерфейс поверх лица — семья деталей «моушн-UI» (ролик 88, 30.11.2026, эталон DgVKcX1R-0d).
// Сила таких рилсов — не Б-роллы, а слой интерфейса над одним дублем: карточки с иконкой и ценой, счётчики минусов,
// гонка полосок с процентами, окно приложения с печатью, сетка дней, лента «ты и остальные», лицо в карточке и кружком.
// Две темы: "dark" (почти чёрный, свечение акцентом) и "light" (кремовый, мягкие пятна) — сцены чередуются dark → light → dark.
// Все детали — функции времени t (сек) с моментом входа a; цвет акцента — из рецепта (C.accent).
import React from "react";
import { C, F, k, lerp, pop, rand, clamp, sharp, inOut } from "../lib";
import { interpolate } from "remotion";
import { fit } from "../fonts";

export type Theme = "dark" | "light";
const ACC = C.accent;
const INK = "#0E0F0C";

const hex = (h: string, a: number) => {
  const m = h.replace("#", "");
  const n = parseInt(m.length === 3 ? m.split("").map((c) => c + c).join("") : m, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

export const SKIN: Record<Theme, { card: string; edge: string; text: string; sub: string; shadow: string; track: string }> = {
  dark: {
    // поверх живого лица — плотнее и с размытием подложки, иначе подпись тонет в фоне (ролик 88, полки за спиной)
    card: "linear-gradient(180deg, rgba(46,47,42,0.78), rgba(22,23,20,0.80))",
    edge: "rgba(255,255,255,0.16)",
    text: "#F4F5F0",
    sub: "rgba(244,245,240,0.55)",
    shadow: "0 18px 50px rgba(0,0,0,0.55)",
    track: "rgba(255,255,255,0.10)",
  },
  light: {
    card: "linear-gradient(180deg, rgba(255,255,255,0.96), rgba(255,255,255,0.86))",
    edge: "rgba(20,20,10,0.08)",
    text: INK,
    sub: "rgba(14,15,12,0.5)",
    shadow: "0 22px 60px rgba(60,50,10,0.18)",
    track: "rgba(14,15,12,0.08)",
  },
};

// ---------- иконки (линейные, 24×24) ----------
const PATHS: Record<string, string> = {
  camera: "M3 8h3l2-3h8l2 3h3v11H3z M12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  mic: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z M5 11a7 7 0 0 0 14 0 M12 18v3",
  film: "M4 4h16v16H4z M8 4v16 M16 4v16 M4 8h4 M4 12h4 M4 16h4 M16 8h4 M16 12h4 M16 16h4",
  coin: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M15 9.5c-.5-1-1.6-1.5-3-1.5-1.7 0-3 .8-3 2s1.3 1.7 3 2 3 .8 3 2-1.3 2-3 2c-1.4 0-2.5-.5-3-1.5 M12 6v2 M12 16v2",
  lang: "M4 5h9 M8.5 3v2 M11 5c-1 4-4 7-7 8 M6 9c1.5 2 3.5 3.5 6 4 M13 21l4-10 4 10 M14.5 17.5h5",
  doll: "M12 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M7 22l1-9h8l1 9 M8 13l-3-3 M16 13l3-3",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2",
  check: "M5 12.5l4.5 4.5L19 7.5",
  cross: "M6 6l12 12 M18 6L6 18",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  users: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M2.5 20c1-3.5 3.5-5.5 6.5-5.5s5.5 2 6.5 5.5 M16 4.5a3.5 3.5 0 0 1 0 6.5 M18 14.5c2 .7 3.2 2.6 3.8 5.5",
  play: "M7 4l13 8-13 8z",
  file: "M6 2h8l5 5v15H6z M14 2v5h5 M9 13h7 M9 17h5",
  bulb: "M9 18h6 M10 21h4 M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z",
  light: "M12 2v3 M4.2 5.2l2.1 2.1 M2 13h3 M19 13h3 M17.7 7.3l2.1-2.1 M7 17a5 5 0 1 1 10 0z M7 20h10",
  text: "M4 6V4h16v2 M12 4v16 M9 20h6",
  chat: "M4 5h16v11H9l-5 4z",
  send: "M3 11l18-8-8 18-2-8z",
  gift: "M3 9h18v4H3z M5 13h14v8H5z M12 9v12 M12 9c-2-4-6-4-6-1.5S10 9 12 9z M12 9c2-4 6-4 6-1.5S14 9 12 9z",
  wand: "M4 20L16 8 M14 6l4 4 M18 3v3 M21 6h-3 M6 4v2 M7 5H5",
  plus: "M12 5v14 M5 12h14",
  minus: "M5 12h14",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
};

export const Ico: React.FC<{ name: string; size?: number; color?: string; width?: number }> = ({ name, size = 40, color = INK, width = 2 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round">
    <path d={PATHS[name] ?? PATHS.spark} />
  </svg>
);

/** квадрат-иконка акцентом (как плитка приложения) */
export const IconTile: React.FC<{ name: string; size?: number; on?: number; glow?: number }> = ({ name, size = 84, on = 1, glow = 0.6 }) => (
  <div
    style={{
      width: size,
      height: size,
      borderRadius: size * 0.28,
      background: on > 0.5 ? `linear-gradient(160deg, ${ACC}, ${hex(ACC, 0.78)})` : "rgba(255,255,255,0.12)",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      boxShadow: on > 0.5 ? `0 0 ${size * 0.45 * glow}px ${hex(ACC, 0.55 * glow)}, inset 0 1px 0 rgba(255,255,255,0.6)` : "none",
      flex: "none",
    }}
  >
    <Ico name={name} size={size * 0.52} color={on > 0.5 ? INK : "rgba(255,255,255,0.7)"} width={2.2} />
  </div>
);

// ---------- вход / выход ----------
/** вход: из размытия и чуть крупнее, лёгкий подъём; выход: размытие и вниз */
export function glassIn(t: number, a: number, out = 999, d = 0.32): React.CSSProperties | null {
  if (t < a || t > out + 0.3) return null;
  const u = k(t, a, d, sharp);
  const o = k(t, out, 0.25, inOut);
  return {
    opacity: Math.min(1, u * 1.6) * (1 - o),
    transform: `translateY(${lerp(26, 0, u) + o * 20}px) scale(${lerp(1.06, 1, u) * lerp(1, 0.96, o)})`,
    filter: `blur(${(1 - u) * 14 + o * 12}px)`,
  };
}

/** кружок-счётчик «−1», «−2» (минусы) или «+1» */
export const RED = "#FF5B4D";
export const Badge: React.FC<{ t: number; a: number; text: string; x: number; y: number; color?: string; size?: number }> = ({ t, a, text, x, y, color = ACC, size = 64 }) => {
  if (t < a) return null;
  const u = pop(t, a, 0.34);
  return (
    <div style={{ position: "absolute", left: x - size / 2, top: y - size / 2, width: size, height: size, borderRadius: size, background: color, color: color === RED ? "#fff" : INK,
      fontFamily: F.inter, fontWeight: 900, fontSize: size * 0.46, display: "flex", alignItems: "center", justifyContent: "center",
      transform: `scale(${u}) rotate(${lerp(-25, 0, Math.min(1, u))}deg)`, boxShadow: `0 0 26px ${hex(color, 0.6)}` }}>
      {text}
    </div>
  );
};

/** карточка: иконка + заголовок + подпись (+ значение справа, счётчик-кружок, перечёркивание, полоска прогресса) */
export const GlassCard: React.FC<{
  t: number; a: number; out?: number; x: number; y: number; w: number; icon: string; title: string; sub?: string; right?: React.ReactNode;
  theme?: Theme; badge?: string; badgeAt?: number; strikeAt?: number; bar?: { a: number; d: number; to: number; label?: string }; glowAt?: number; size?: number;
}> = ({ t, a, out = 999, x, y, w, icon, title, sub, right, theme = "dark", badge, badgeAt, strikeAt, bar, glowAt, size = 1 }) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const g = glowAt !== undefined ? k(t, glowAt, 0.3) : 0;
  const str = strikeAt !== undefined ? k(t, strikeAt, 0.35, sharp) : 0;
  const pad = 26 * size;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, ...st }}>
      <div style={{ position: "relative", borderRadius: 30 * size, background: S.card, backdropFilter: "blur(18px)", border: `1.5px solid ${g > 0 ? hex(ACC, 0.4 + 0.5 * g) : S.edge}`,
        boxShadow: `${S.shadow}${g > 0 ? `, 0 0 ${40 * g}px ${hex(ACC, 0.35 * g)}` : ""}`, padding: pad }}>
        <div style={{ display: "flex", alignItems: "center", gap: 22 * size }}>
          <IconTile name={icon} size={78 * size} glow={theme === "dark" ? 0.7 : 0.25} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 40 * size, color: S.text, letterSpacing: "-0.02em", lineHeight: 1.1 }}>{title}</div>
            {sub && <div style={{ fontFamily: F.inter, fontWeight: 500, fontSize: 26 * size, color: S.sub, marginTop: 4 }}>{sub}</div>}
          </div>
          {right && <div style={{ fontFamily: F.inter, fontWeight: 900, fontSize: 44 * size, color: theme === "dark" ? ACC : INK, whiteSpace: "nowrap" }}>{right}</div>}
        </div>
        {bar && (
          <div style={{ marginTop: 20 * size }}>
            {bar.label && t >= bar.a && <div style={{ fontFamily: F.inter, fontWeight: 700, fontSize: 28 * size, color: S.sub, marginBottom: 8 }}>{bar.label}</div>}
            <div style={{ height: 12 * size, borderRadius: 12, background: S.track, overflow: "hidden" }}>
              <div style={{ height: "100%", width: `${100 * bar.to * k(t, bar.a, bar.d, sharp)}%`, background: ACC, borderRadius: 12, boxShadow: `0 0 14px ${hex(ACC, 0.7)}` }} />
            </div>
          </div>
        )}
        {str > 0 && (
          <div style={{ position: "absolute", left: pad * 0.6, top: "50%", height: 7, width: `calc(${str * 100}% - ${pad * 1.2 * str}px)`, background: ACC,
            borderRadius: 6, transform: "rotate(-4deg)", boxShadow: `0 0 16px ${hex(ACC, 0.8)}` }} />
        )}
      </div>
      {badge && badgeAt !== undefined && <Badge t={t} a={badgeAt} text={badge} x={6} y={6} />}
    </div>
  );
};

/** маленькая плитка у головы: иконка + подпись (как «ноутбук», «2 000 сом» у донора) */
export const SideTile: React.FC<{ t: number; a: number; out?: number; x: number; y: number; icon: string; label: string; sub?: string; theme?: Theme; badge?: string; badgeAt?: number; badgeColor?: string; dimAt?: number; glowAt?: number }> = ({
  t, a, out = 999, x, y, icon, label, sub, theme = "dark", badge, badgeAt, badgeColor, dimAt, glowAt,
}) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const dim = dimAt !== undefined ? k(t, dimAt, 0.3) : 0;
  const g = glowAt !== undefined ? k(t, glowAt, 0.3) : 0;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: 210, ...st, opacity: (st.opacity as number) * (1 - 0.55 * dim) }}>
      <div style={{ borderRadius: 30, background: S.card, backdropFilter: "blur(18px)", border: `1.5px solid ${g > 0 ? hex(ACC, 0.9 * g + 0.1) : S.edge}`, boxShadow: `${S.shadow}${g ? `, 0 0 ${36 * g}px ${hex(ACC, 0.45 * g)}` : ""}`,
        padding: "24px 16px 20px", display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
        <IconTile name={icon} size={84} on={1 - dim} />
        <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 34, color: S.text, textAlign: "center", lineHeight: 1.1 }}>{label}</div>
        {sub && <div style={{ fontFamily: F.inter, fontWeight: 500, fontSize: 21, color: S.sub, textAlign: "center", marginTop: -6 }}>{sub}</div>}
      </div>
      {badge && badgeAt !== undefined && <Badge t={t} a={badgeAt} text={badge} x={10} y={10} size={56} color={badgeColor} />}
    </div>
  );
};

/** гонка полосок: строки с иконкой, подписью и процентом; победитель светится и получает галочку */
export type Race = { icon: string; label: string; a: number; d: number; to: number; win?: boolean };
export const RaceBars: React.FC<{ t: number; out?: number; x: number; y: number; w: number; rows: Race[]; theme?: Theme; unit?: string }> = ({ t, out = 999, x, y, w, rows, theme = "dark", unit = "%" }) => {
  const S = SKIN[theme];
  return (
    <>
      {rows.map((r, i) => {
        const st = glassIn(t, r.a - 0.15, out);
        if (!st) return null;
        const u = k(t, r.a, r.d, (v) => v);
        const val = r.to * interpolate(u, [0, 1], [0, 1], clamp);
        const done = r.win && u >= 1;
        const g = r.win ? k(t, r.a + r.d * 0.6, 0.4) : 0;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y + i * 150, width: w, ...st }}>
            <div style={{ borderRadius: 26, background: S.card, border: `1.5px solid ${g ? hex(ACC, 0.25 + 0.7 * g) : S.edge}`, boxShadow: `${S.shadow}${g ? `, 0 0 ${44 * g}px ${hex(ACC, 0.4 * g)}` : ""}`, padding: "22px 26px" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
                <IconTile name={r.icon} size={56} on={r.win ? 1 : 0} />
                <div style={{ flex: 1, fontFamily: F.inter, fontWeight: 800, fontSize: 34, color: S.text }}>{r.label}</div>
                <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 34, color: r.win ? ACC : S.sub, fontVariantNumeric: "tabular-nums" }}>
                  {Math.round(val)}
                  {unit}
                </div>
              </div>
              <div style={{ marginTop: 16, height: 12, borderRadius: 12, background: S.track, overflow: "hidden" }}>
                <div style={{ height: "100%", width: `${val}%`, background: r.win ? ACC : "rgba(255,255,255,0.45)", borderRadius: 12, boxShadow: r.win ? `0 0 14px ${hex(ACC, 0.8)}` : "none" }} />
              </div>
            </div>
            {done && <Badge t={t} a={r.a + r.d} text="✓" x={w - 8} y={8} size={54} />}
          </div>
        );
      })}
    </>
  );
};

/** окно приложения: шапка с точками, тёмный экран с печатью строк, внизу шаги-чипы «1 → 2» */
export const AppWindow: React.FC<{
  t: number; a: number; out?: number; x: number; y: number; w: number; h?: number; title: string; note?: string;
  lines: { text: string; a: number; per?: number; replace?: number }[]; chips?: { label: string; a: number }[]; progress?: { a: number; d: number }; theme?: Theme;
}> = ({ t, a, out = 999, x, y, w, h = 330, title, note, lines, chips = [], progress, theme = "light" }) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  // строка с replace стирается к моменту replace (следующая печатается на её месте)
  const live = lines.filter((l) => t >= l.a && (l.replace === undefined || t < l.replace));
  const cur = live[live.length - 1];
  const n = cur ? Math.min(cur.text.length, Math.floor((t - cur.a) / (cur.per ?? 0.045))) : 0;
  const blink = Math.floor(t * 2.4) % 2 === 0;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, ...st }}>
      <div style={{ borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}`, boxShadow: S.shadow, padding: 22 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
          {["#FF5F57", "#FEBC2E", "#28C840"].map((c) => <div key={c} style={{ width: 16, height: 16, borderRadius: 16, background: c }} />)}
          <div style={{ flex: 1, textAlign: "center", fontFamily: F.inter, fontWeight: 700, fontSize: 24, color: S.sub }}>{title}</div>
          {note && <div style={{ fontFamily: F.inter, fontWeight: 700, fontSize: 22, color: S.sub }}>{note}</div>}
        </div>
        <div style={{ height: h, borderRadius: 20, background: "#0C0D0B", display: "flex", alignItems: "center", justifyContent: "center", padding: 30, position: "relative" }}>
          <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 40, color: "#F4F5F0", textAlign: "center", lineHeight: 1.25 }}>
            {cur ? cur.text.slice(0, n) : ""}
            <span style={{ opacity: blink ? 1 : 0, color: ACC }}>|</span>
          </div>
        </div>
        {progress && (
          <div style={{ display: "flex", gap: 6, marginTop: 16 }}>
            {Array.from({ length: 12 }, (_, i) => (
              <div key={i} style={{ flex: 1, height: 20, borderRadius: 5, background: k(t, progress.a + (i * progress.d) / 12, 0.1) > 0.5 ? ACC : S.track }} />
            ))}
          </div>
        )}
        {chips.length > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: 14, marginTop: 18 }}>
            {chips.map((c, i) => {
              const u = pop(t, c.a, 0.3);
              if (t < c.a) return null;
              return (
                <React.Fragment key={i}>
                  {i > 0 && <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 30, color: S.sub, opacity: u }}>→</div>}
                  <div style={{ transform: `scale(${u})`, display: "flex", alignItems: "center", gap: 10, borderRadius: 16, border: `2px solid ${S.edge}`, background: theme === "light" ? "#fff" : "rgba(255,255,255,0.06)", padding: "10px 18px" }}>
                    <div style={{ width: 34, height: 34, borderRadius: 9, background: ACC, color: INK, fontFamily: F.inter, fontWeight: 900, fontSize: 22, display: "flex", alignItems: "center", justifyContent: "center" }}>{i + 1}</div>
                    <div style={{ fontFamily: F.inter, fontWeight: 700, fontSize: 26, color: S.text }}>{c.label}</div>
                  </div>
                </React.Fragment>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

/** карточка-список с галочками: строки появляются по своему времени (как «автомат» делает список дел) */
export const CheckCard: React.FC<{ t: number; a: number; out?: number; x: number; y: number; w: number; icon: string; title: string; tag?: string; rows: { text: string; a: number; ok?: boolean }[]; theme?: Theme }> = ({
  t, a, out = 999, x, y, w, icon, title, tag, rows, theme = "light",
}) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, ...st }}>
      <div style={{ borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}`, boxShadow: S.shadow, padding: "24px 28px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 12 }}>
          <IconTile name={icon} size={52} glow={0.3} />
          <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 32, color: S.text }}>{title}</div>
          {tag && <div style={{ fontFamily: F.inter, fontWeight: 800, fontSize: 18, color: INK, background: ACC, borderRadius: 8, padding: "4px 10px" }}>{tag}</div>}
        </div>
        {rows.map((r, i) => {
          if (t < r.a) return null;
          const u = k(t, r.a, 0.28);
          const ok = r.ok !== false;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 14, marginTop: 12, opacity: u, transform: `translateX(${lerp(-20, 0, u)}px)`, filter: `blur(${(1 - u) * 6}px)` }}>
              <div style={{ width: 36, height: 36, borderRadius: 36, background: ok ? ACC : "#FF5B4D", display: "flex", alignItems: "center", justifyContent: "center", flex: "none" }}>
                <Ico name={ok ? "check" : "cross"} size={24} color={ok ? INK : "#fff"} width={3} />
              </div>
              <div style={{ fontFamily: F.inter, fontWeight: 600, fontSize: 30, color: S.text }}>{r.text}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/** сетка дней: клетки заливаются по порядку за d секунд, потом (необязательно) перечёркиваются */
export const GridFill: React.FC<{ t: number; a: number; out?: number; x: number; y: number; w: number; cols?: number; n?: number; fill: { a: number; d: number }; strikeAt?: number; icon?: string; title: string; sub?: string; theme?: Theme }> = ({
  t, a, out = 999, x, y, w, cols = 10, n = 30, fill, strikeAt, icon = "clock", title, sub, theme = "dark",
}) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const gap = 10;
  const cell = Math.floor((w - 60 - gap * (cols - 1)) / cols); // 56 паддинг + 3 рамка: иначе последняя клетка ряда переносится (ролик 88, критик)
  const str = strikeAt !== undefined ? k(t, strikeAt, 0.4, sharp) : 0;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, ...st }}>
      <div style={{ borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}`, boxShadow: S.shadow, padding: 28, position: "relative" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 18 }}>
          <IconTile name={icon} size={52} glow={0.4} />
          <div style={{ fontFamily: F.head, fontSize: 48, color: S.text, textTransform: "uppercase" }}>{title}</div>
          {sub && <div style={{ fontFamily: F.inter, fontWeight: 500, fontSize: 22, color: S.sub }}>{sub}</div>}
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap, justifyContent: "center" }}>
          {Array.from({ length: n }, (_, i) => {
            const on = k(t, fill.a + (i * fill.d) / n, 0.12);
            return <div key={i} style={{ width: cell, height: cell, borderRadius: 8, background: on > 0.5 ? ACC : S.track, transform: `scale(${lerp(0.7, 1, on)})`, boxShadow: on > 0.5 ? `0 0 10px ${hex(ACC, 0.5)}` : "none" }} />;
          })}
        </div>
        {str > 0 && (
          <div style={{ position: "absolute", left: 30, top: "58%", height: 10, width: `${str * 92}%`, background: "#FF5B4D", borderRadius: 8, transform: "rotate(-9deg)", transformOrigin: "left center", boxShadow: "0 0 18px rgba(255,91,77,0.7)" }} />
        )}
      </div>
    </div>
  );
};

/** лента «ты и остальные»: точки-люди уезжают вперёд, «сен» остаётся позади */
export const DotsLine: React.FC<{ t: number; a: number; out?: number; y: number; me: string; moveAt: number; n?: number; theme?: Theme }> = ({ t, a, out = 999, y, me, moveAt, n = 5, theme = "dark" }) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const m = k(t, moveAt, 1.4, inOut);
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: y, height: 130, ...st }}>
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, bottom: 0, borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}` }} />
      <div style={{ position: "absolute", left: 40, right: 40, top: 64, height: 4, background: S.track, borderRadius: 4 }} />
      {Array.from({ length: n }, (_, i) => {
        const base = 230 + i * 120;
        const xx = lerp(base, 640 + i * 62, m);
        return (
          <div key={i} style={{ position: "absolute", left: xx - 30, top: 36, width: 60, height: 60, borderRadius: 60, background: theme === "dark" ? "#2A2B27" : "#fff", border: `2px solid ${S.edge}`, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Ico name="user" size={34} color={S.sub} />
          </div>
        );
      })}
      <div style={{ position: "absolute", left: 70, top: 30, width: 72, height: 72, borderRadius: 72, background: ACC, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 0 24px ${hex(ACC, 0.7)}` }}>
        <Ico name="user" size={40} color={INK} width={2.4} />
      </div>
      <div style={{ position: "absolute", left: 60, top: 106, width: 92, textAlign: "center", fontFamily: F.inter, fontWeight: 800, fontSize: 22, color: ACC }}>{me}</div>
    </div>
  );
};

/** окно-сообщение (комментарий, директ, Telegram): шапка приложения, строка печатается, справа «отправить» */
export const MsgCard: React.FC<{ t: number; a: number; out?: number; x: number; y: number; w: number; app: string; icon?: string; text?: string; typeA?: number; sentAt?: number; chip?: { icon: string; label: string; a: number }; theme?: Theme }> = ({
  t, a, out = 999, x, y, w, app, icon = "chat", text, typeA, sentAt, chip, theme = "light",
}) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const n = text && typeA !== undefined ? Math.max(0, Math.min(text.length, Math.floor((t - typeA) / 0.06))) : 0;
  const sent = sentAt !== undefined && t >= sentAt;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, ...st }}>
      <div style={{ borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}`, boxShadow: S.shadow, padding: "22px 26px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <IconTile name={icon} size={50} glow={0.3} />
          <div style={{ flex: 1, fontFamily: F.inter, fontWeight: 800, fontSize: 30, color: S.text }}>{app}</div>
        </div>
        {text !== undefined && (
          <div style={{ display: "flex", alignItems: "center", gap: 14, marginTop: 18, borderRadius: 20, background: S.track, padding: "16px 20px" }}>
            <div style={{ flex: 1, fontFamily: F.inter, fontWeight: 700, fontSize: 34, color: S.text }}>
              {text.slice(0, n)}
              {!sent && <span style={{ opacity: Math.floor(t * 2.4) % 2 ? 0 : 1, color: theme === "light" ? INK : ACC }}>|</span>}
            </div>
            <div style={{ width: 52, height: 52, borderRadius: 52, background: sent ? ACC : S.track, display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${sent ? lerp(1.25, 1, k(t, sentAt!, 0.25)) : 1})` }}>
              <Ico name={sent ? "check" : "send"} size={28} color={INK} width={2.4} />
            </div>
          </div>
        )}
        {chip && t >= chip.a && (
          <div style={{ display: "inline-flex", alignItems: "center", gap: 12, marginTop: 16, borderRadius: 18, background: INK, padding: "12px 20px", transform: `scale(${pop(t, chip.a, 0.3)})`, transformOrigin: "left center" }}>
            <Ico name={chip.icon} size={30} color={ACC} />
            <div style={{ fontFamily: F.inter, fontWeight: 700, fontSize: 28, color: "#fff" }}>{chip.label}</div>
          </div>
        )}
      </div>
    </div>
  );
};

// ---------- лицо в карточке и кружком ----------
export type Rect = { x: number; y: number; w: number; h: number; r: number };
export const FULL: Rect = { x: 0, y: 0, w: 1080, h: 1920, r: 0 };
const mix = (p: Rect, q: Rect, u: number): Rect => ({ x: lerp(p.x, q.x, u), y: lerp(p.y, q.y, u), w: lerp(p.w, q.w, u), h: lerp(p.h, q.h, u), r: lerp(p.r, q.r, u) });

/** лицо (children — полноэкранный слой 1080×1920, обычно <LitsoVid/>) в окне-рамке; рамка переезжает from → to за d секунд с момента a.
 *  fy — где на исходном кадре лицо (доля высоты): при обрезке лицо держится в верхней трети окна. */
export const FaceFrame: React.FC<{ t: number; a: number; from?: Rect; to: Rect; d?: number; fx?: number; fy?: number; zoom?: number; theme?: Theme; glow?: boolean; children: React.ReactNode }> = ({
  t, a, from = FULL, to, d = 0.5, fx = 0.5, fy = 0.36, zoom = 1, theme = "dark", glow = false, children,
}) => {
  const u = k(t, a, d, inOut);
  const R = mix(from, to, u);
  return <FaceBox R={R} card={u} fx={fx} fy={fy} zoom={zoom} theme={theme} glow={glow}>{children}</FaceBox>;
};

/** окно лица по готовому прямоугольнику R (card 0..1 — насколько это уже карточка: рамка и тень).
 *  zoom — дополнительное увеличение внутри окна (кружок ×2: лицо, а не пол-тела); fx, fy — где лицо на исходном кадре. */
export const FaceBox: React.FC<{ R: Rect; card?: number; fx?: number; fy?: number; zoom?: number; theme?: Theme; glow?: boolean; filter?: string; children: React.ReactNode }> = ({
  R, card = 1, fx = 0.5, fy = 0.36, zoom = 1, theme = "dark", glow = false, filter, children,
}) => {
  const s = Math.max(R.w / 1080, R.h / 1920) * zoom;
  const iw = 1080 * s;
  const ih = 1920 * s;
  const ox = Math.min(0, Math.max(R.w - iw, R.w / 2 - fx * iw));
  const oy = Math.min(0, Math.max(R.h - ih, R.h * (R.w === R.h ? 0.5 : 0.4) - fy * ih));
  const on = card > 0.02;
  return (
    <div style={{ position: "absolute", left: R.x, top: R.y, width: R.w, height: R.h, borderRadius: R.r, overflow: "hidden", filter,
      boxShadow: on ? `${SKIN[theme].shadow}${glow ? `, 0 0 50px ${hex(ACC, 0.35)}` : ""}` : "none", border: on ? `${2 * card}px solid ${theme === "dark" ? "rgba(255,255,255,0.16)" : "rgba(255,255,255,0.9)"}` : "none" }}>
      <div style={{ position: "absolute", left: ox, top: oy, width: 1080, height: 1920, transform: `scale(${s})`, transformOrigin: "0 0" }}>{children}</div>
    </div>
  );
};

/** дорожка лица на весь ролик: ключи [время, окно|null]; между соседними окнами — переезд d с; null — лица нет (кадр типографики).
 *  Возвращает окно на момент t и насколько это карточка (для рамки). */
export type FaceKey = { a: number; R: Rect | null; d?: number; zoom?: number };
export function faceAt(keys: FaceKey[], t: number): { R: Rect; card: number; zoom: number } | null {
  let i = -1;
  keys.forEach((q, j) => { if (t >= q.a) i = j; });
  if (i < 0 || !keys[i].R) return null;
  const cur = keys[i];
  const prev = i > 0 ? keys[i - 1] : null;
  const z1 = cur.zoom ?? 1;
  const cardOf = (r: Rect) => (r.w >= 1080 ? 0 : 1);
  if (!prev || !prev.R) return { R: cur.R!, card: cardOf(cur.R!), zoom: z1 };
  const u = k(t, cur.a, cur.d ?? 0.45, inOut);
  return { R: mix(prev.R, cur.R!, u), card: lerp(cardOf(prev.R), cardOf(cur.R!), u), zoom: lerp(prev.zoom ?? 1, z1, u) };
}

// ---------- субтитр-капсула, большое число, лента уведомлений, короткий путь ----------
/** субтитр 1–3 слова в стеклянной капсуле (как у эталона): звучащее слово ярко, остальные приглушены; тема сцены — цвет капсулы */
export const GlassSub: React.FC<{ t: number; chunks: { a: number; b: number; ws: { text: string; start: number; end: number }[] }[]; theme: Theme; y?: number; hide?: boolean; box?: { x: number; w: number } }> = ({ t, chunks, theme, y = 1330, hide, box }) => {
  if (hide) return null;
  const c = chunks.find((x) => t >= x.a - 0.03 && t < x.b);
  if (!c) return null;
  const u = k(t, c.a - 0.03, 0.18, sharp);
  const dark = theme === "dark";
  // капсула в одну строку и не шире окна лица (карточка) или безопасной зоны: кегль подгоняется под ширину
  const bx = box ?? { x: 140, w: 800 };
  const line = c.ws.map((w) => w.text.replace(/[«»"…]/g, "")).join(" ");
  const fs = Math.min(box ? 48 : 54, fit(line, F.inter, bx.w - 76 - 14 * (c.ws.length - 1) * 0.3, 54, 800));
  return (
    <div style={{ position: "absolute", left: bx.x, width: bx.w, top: y, display: "flex", justifyContent: "center" }}>
      <div style={{ display: "flex", gap: 14 * fs / 54, flexWrap: "nowrap", whiteSpace: "nowrap", justifyContent: "center", padding: "14px 26px", borderRadius: 26,
        background: dark ? "rgba(14,15,12,0.62)" : "rgba(255,255,255,0.92)", border: `1.5px solid ${dark ? "rgba(255,255,255,0.12)" : "rgba(14,15,12,0.06)"}`,
        boxShadow: dark ? "0 10px 30px rgba(0,0,0,0.45)" : "0 10px 30px rgba(60,50,10,0.16)", backdropFilter: "blur(14px)",
        opacity: Math.min(1, u * 1.5), transform: `translateY(${lerp(14, 0, u)}px) scale(${lerp(0.96, 1, u)})` }}>
        {c.ws.map((w, i) => {
          const on = t >= w.start - 0.03;
          return (
            <span key={i} style={{ fontFamily: F.inter, fontWeight: 800, fontSize: fs, letterSpacing: "-0.01em", lineHeight: 1.1,
              color: dark ? (on ? "#FFFFFF" : "rgba(255,255,255,0.38)") : on ? INK : "rgba(14,15,12,0.32)" }}>
              {w.text.replace(/[«»"…]/g, "")}
            </span>
          );
        })}
      </div>
    </div>
  );
};

/** большое число со счётом (0 → to за d с) и подписью — «20 000 подписчик» */
export const BigNum: React.FC<{ t: number; a: number; out?: number; to: number; d?: number; sub?: string; y?: number; theme?: Theme; size?: number }> = ({ t, a, out = 999, to, d = 0.9, sub, y = 300, theme = "dark", size = 300 }) => {
  if (t < a || t > out + 0.3) return null;
  const u = k(t, a, 0.3, sharp);
  const o = k(t, out, 0.25, inOut);
  const v = Math.round(to * interpolate(t, [a, a + d], [0, 1], { ...clamp, easing: sharp }));
  const txt = v.toLocaleString("ru-RU").replace(/ |\s/g, " ");
  const fs = Math.min(size, fit(to.toLocaleString("ru-RU").replace(/ |\s/g, " "), F.head, 900, size));
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: y, display: "flex", flexDirection: "column", alignItems: "center", opacity: Math.min(1, u * 1.5) * (1 - o),
      transform: `scale(${lerp(1.12, 1, u) * lerp(1, 0.94, o)}) translateY(${-o * 30}px)`, filter: `blur(${(1 - u) * 12 + o * 10}px)` }}>
      <div style={{ fontFamily: F.head, fontSize: fs, lineHeight: 0.95, color: theme === "dark" ? ACC : INK, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap",
        textShadow: theme === "dark" ? `0 0 50px ${hex(ACC, 0.45)}` : "none" }}>{txt}</div>
      {sub && <div style={{ marginTop: 10, fontFamily: F.inter, fontWeight: 700, fontSize: 44, color: theme === "dark" ? "rgba(255,255,255,0.8)" : "rgba(14,15,12,0.6)" }}>{sub}</div>}
    </div>
  );
};

/** лента уведомлений: строки-капсулы с иконкой сыплются сверху вниз по своим моментам (тема «все об этом говорят») */
export const Notifs: React.FC<{ t: number; out?: number; x?: number; y: number; w?: number; rows: { icon: string; text: string; a: number }[]; theme?: Theme }> = ({ t, out = 999, x = 110, y, w = 860, rows, theme = "dark" }) => {
  const S = SKIN[theme];
  return (
    <>
      {rows.map((r, i) => {
        const st = glassIn(t, r.a, out, 0.28);
        if (!st) return null;
        const last = rows.filter((q) => t >= q.a).length - 1 === i;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y + i * 112, width: w, ...st }}>
            <div style={{ display: "flex", alignItems: "center", gap: 18, borderRadius: 24, background: S.card, border: `1.5px solid ${last ? hex(ACC, 0.6) : S.edge}`,
              boxShadow: `${S.shadow}${last ? `, 0 0 30px ${hex(ACC, 0.25)}` : ""}`, padding: "16px 22px" }}>
              <IconTile name={r.icon} size={56} glow={last ? 0.6 : 0.2} on={last ? 1 : 0} />
              <div style={{ flex: 1, fontFamily: F.inter, fontWeight: 800, fontSize: 36, color: S.text }}>{r.text}</div>
              {i === 0 && <div style={{ fontFamily: F.inter, fontWeight: 600, fontSize: 22, color: S.sub }}>азыр</div>}
            </div>
          </div>
        );
      })}
    </>
  );
};

/** короткий путь: ряд серых узлов (сервисы, попытки), точка «сен» перелетает дугой над ними сразу к цели (светится) */
export const Shortcut: React.FC<{ t: number; a: number; out?: number; y: number; me: string; goal: string; jumpAt: number; n?: number; theme?: Theme }> = ({ t, a, out = 999, y, me, goal, jumpAt, n = 6, theme = "dark" }) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  const S = SKIN[theme];
  const x0 = 120, x1 = 820;
  const u = k(t, jumpAt, 0.9, inOut);
  const mx = lerp(x0, x1, u);
  const arr = k(t, jumpAt + 0.8, 0.3);
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: y, height: 220, ...st }}>
      <div style={{ position: "absolute", inset: 0, borderRadius: 30, background: S.card, border: `1.5px solid ${S.edge}` }} />
      <svg width={960} height={220} style={{ position: "absolute", left: 0, top: 0 }}>
        <line x1={x0} y1={150} x2={x1} y2={150} stroke={S.track} strokeWidth={4} strokeDasharray="10 12" />
        <path d={`M ${x0} 150 Q ${(x0 + x1) / 2} ${-90} ${x1} 150`} stroke={ACC} strokeWidth={4} fill="none" strokeDasharray={1400} strokeDashoffset={1400 * (1 - u)} opacity={0.9} />
      </svg>
      {Array.from({ length: n }, (_, i) => {
        const xx = lerp(x0 + 130, x1 - 130, i / (n - 1));
        return <div key={i} style={{ position: "absolute", left: xx - 22, top: 128, width: 44, height: 44, borderRadius: 12, background: theme === "dark" ? "#4A4B45" : "#D9D5C6", border: `2px solid ${theme === "dark" ? "rgba(255,255,255,0.3)" : S.edge}`, opacity: lerp(1, 0.4, u) }} />;
      })}
      <div style={{ position: "absolute", left: x1 - 36, top: 114, width: 72, height: 72, borderRadius: 20, background: arr > 0 ? ACC : "#2A2B27", boxShadow: arr > 0 ? `0 0 ${30 * arr}px ${hex(ACC, 0.7)}` : "none", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${lerp(1, 1.15, arr)})` }}>
        <Ico name="gift" size={40} color={arr > 0 ? INK : "rgba(255,255,255,0.6)"} />
      </div>
      <div style={{ position: "absolute", left: x1 - 80, top: 196, width: 160, textAlign: "center", fontFamily: F.inter, fontWeight: 800, fontSize: 24, color: S.text }}>{goal}</div>
      <div style={{ position: "absolute", left: mx - 34, top: 116 - Math.sin(u * Math.PI) * 120, width: 68, height: 68, borderRadius: 68, background: ACC, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 0 24px ${hex(ACC, 0.7)}` }}>
        <Ico name="user" size={38} color={INK} width={2.4} />
      </div>
      <div style={{ position: "absolute", left: x0 - 50, top: 196, width: 100, textAlign: "center", fontFamily: F.inter, fontWeight: 800, fontSize: 24, color: ACC, opacity: 1 - u }}>{me}</div>
    </div>
  );
};

// ---------- фоны ----------
/** тёмный фон со световыми лентами акцента (медленно текут) / светлый кремовый с мягкими пятнами */
export const GlowBg: React.FC<{ t: number; theme?: Theme; seed?: number }> = ({ t, theme = "dark", seed = 1 }) => {
  if (theme === "light") {
    return (
      <div style={{ position: "absolute", inset: 0, background: "#F6F4EC", overflow: "hidden" }}>
        {[0, 1, 2].map((i) => {
          const x = 200 + 700 * rand(seed + i) + 60 * Math.sin(t * 0.5 + i);
          const y = 500 + 1100 * rand(seed + i + 7) + 50 * Math.cos(t * 0.4 + i);
          return <div key={i} style={{ position: "absolute", left: x - 380, top: y - 380, width: 760, height: 760, borderRadius: 760, background: `radial-gradient(circle, ${hex(ACC, 0.55)}, ${hex(ACC, 0)} 70%)`, filter: "blur(30px)" }} />;
        })}
      </div>
    );
  }
  const ph = t * 0.12 + seed;
  return (
    <div style={{ position: "absolute", inset: 0, background: "radial-gradient(120% 80% at 50% 30%, #161712, #070806 70%)", overflow: "hidden" }}>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <filter id="gb" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6" /></filter>
          <linearGradient id="gl" x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor={ACC} stopOpacity="0" />
            <stop offset="0.5" stopColor={ACC} stopOpacity="0.9" />
            <stop offset="1" stopColor={ACC} stopOpacity="0" />
          </linearGradient>
        </defs>
        {Array.from({ length: 7 }, (_, i) => {
          const o = i * 34 + 40 * Math.sin(ph + i * 0.7);
          const d = `M -100 ${1900 - o} C 300 ${1500 - o * 1.2}, 700 ${1250 - o}, 1200 ${700 - o * 1.4}`;
          return <path key={i} d={d} stroke="url(#gl)" strokeWidth={i === 3 ? 5 : 2} fill="none" opacity={i === 3 ? 0.9 : 0.35} filter={i === 3 ? "url(#gb)" : undefined} />;
        })}
        <path d={`M -100 ${1900 - 102} C 300 ${1500 - 122}, 700 ${1250 - 102}, 1200 ${700 - 143}`} stroke={ACC} strokeWidth={1.5} fill="none" opacity={0.8} />
      </svg>
    </div>
  );
};

/** огромное слово на весь экран (узкий капс) с подписью под ним — «3 АЙ», «ПЛЮСТАРЫ», «АРТТА» */
export const HugeWord: React.FC<{ t: number; a: number; out?: number; text: string; sub?: string; y?: number; theme?: Theme; icon?: string; size?: number }> = ({ t, a, out = 999, text, sub, y = 760, theme = "dark", icon, size = 260 }) => {
  if (t < a || t > out + 0.3) return null;
  const u = k(t, a, 0.3, sharp);
  const o = k(t, out, 0.22, inOut);
  const col = theme === "dark" ? ACC : INK;
  const fs = Math.min(size, fit(text.toUpperCase(), F.head, 800, size)); // 800: справа кнопки Instagram (край 950), слева столько же
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: y, display: "flex", flexDirection: "column", alignItems: "center", opacity: Math.min(1, u * 1.5) * (1 - o),
      transform: `scale(${lerp(1.18, 1, u) * lerp(1, 0.94, o)})`, filter: `blur(${(1 - u) * 16 + o * 10}px)` }}>
      {icon && <div style={{ marginBottom: 30, transform: `scale(${pop(t, a + 0.08, 0.35)})` }}><IconTile name={icon} size={130} /></div>}
      <div style={{ fontFamily: F.head, fontSize: fs, lineHeight: 0.95, color: col, textTransform: "uppercase", whiteSpace: "nowrap",
        textShadow: theme === "dark" ? `0 0 40px ${hex(ACC, 0.45)}` : "0 10px 30px rgba(0,0,0,0.12)" }}>{text}</div>
      {sub && <div style={{ marginTop: 14, fontFamily: F.inter, fontWeight: 700, fontSize: 40, color: theme === "dark" ? "rgba(255,255,255,0.75)" : "rgba(14,15,12,0.6)" }}>{sub}</div>}
    </div>
  );
};

/** заголовок сцены вверху слева (крупный капс + подпись) — как «МОНТАЖ / канча убакыт кетет?» */
export const SceneHead: React.FC<{ t: number; a: number; out?: number; title: string; sub?: string; x?: number; y?: number; theme?: Theme }> = ({ t, a, out = 999, title, sub, x = 70, y = 250, theme = "dark" }) => {
  const st = glassIn(t, a, out);
  if (!st) return null;
  return (
    <div style={{ position: "absolute", left: x, top: y, ...st }}>
      <div style={{ fontFamily: F.head, fontSize: 104, lineHeight: 1, color: theme === "dark" ? "#F4F5F0" : INK, textTransform: "uppercase" }}>{title}</div>
      {sub && <div style={{ fontFamily: F.inter, fontWeight: 700, fontSize: 34, color: theme === "dark" ? ACC : "rgba(14,15,12,0.55)", marginTop: 6 }}>{sub}</div>}
    </div>
  );
};

/** курсор-стрелка: подъезжает к точке (x, y) и щёлкает в момент click (кружок-волна) */
export const Cursor: React.FC<{ t: number; a: number; click: number; out?: number; from: [number, number]; x: number; y: number }> = ({ t, a, click, out = 999, from, x, y }) => {
  if (t < a || t > out) return null;
  const u = k(t, a, Math.max(0.2, click - a - 0.05), inOut);
  const cx = lerp(from[0], x, u), cy = lerp(from[1], y, u);
  const c = k(t, click, 0.35);
  const press = t >= click && t < click + 0.12 ? 0.86 : 1;
  return (
    <>
      {t >= click && <div style={{ position: "absolute", left: x - 50 * c, top: y - 50 * c, width: 100 * c, height: 100 * c, borderRadius: 100, border: `3px solid ${hex(ACC, 1 - c)}` }} />}
      <svg width={64} height={64} viewBox="0 0 24 24" style={{ position: "absolute", left: cx - 6, top: cy - 4, transform: `scale(${press})`, transformOrigin: "6px 4px", filter: "drop-shadow(0 4px 8px rgba(0,0,0,0.35))" }}>
        <path d="M5 3l14 8-6 1.5L10 19z" fill="#fff" stroke={INK} strokeWidth={1.6} strokeLinejoin="round" />
      </svg>
    </>
  );
};
