import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useCurrentFrame } from "remotion";
import { BODY_END, FPS, H, W, has, words, type Word } from "./lib";
import { useFonts } from "./fonts";
import { BehindText, BigSmall, Flash, PullIn, PushCut, ScrambleIn, TON_SLOVO, TypeOn, fitF, tonNow, type Part } from "./kit/trend";
import { Clip, chunks } from "./kit/live";
import { B, P, naVideo } from "./kit/vary/recept";
import { Fon } from "./kit/vary/fon";
import { Subs } from "./kit/vary/subs";
import { CTA } from "./settings";
import { Poverh } from "./Poverh";
import { Sound, type Cue } from "./sound";
import { Handle } from "./ui";
// @ts-ignore — план появляется вместе с нарезкой (rezka.py rez), в пустом шаблоне его нет
import PLAN from "./plan.json";
import STYKI from "./styki.json";

/**
 * Ролик из живой записи: сцену целиком ведёт src/plan.json (инструменты/plan.py), код править не нужно.
 *   rezka.py rez …  → public/clips/zapis.mp4 + voice.wav + words.json + styki.json и заготовка плана; Reel.tsx начинает показывать этот файл.
 * Что откуда берётся:
 *   kadr      front | side — запись, broll:<файл> — клип из public/clips поверх записи, grafika — фон из рецепта, vyrezka — человек на фоне рецепта
 *   krupnost  1 | 2 | 3 — крупность записи; смена встаёт ровно на стык нарезки, стык без смены крупности прячется сам
 *   tekst_vid build — субтитры; bigsmall, cifra — мелкое + огромное ключевое; scramble — ключевое из букв; type — печать; net — без текста;
 *             behind — слово за головой (нужна вырезка public/clips/zapis-vyrezka.webm, её нет — покажет как bigsmall)
 *   perehod   cut | jump — голая склейка, push | pull | flash | cold;   zvuk — эффекты из public/sfx (нет файла — тишина)
 * Необязательное в корне плана: fokus [x, y] — куда наезжать, % кадра (по умолчанию 50, 36); sub_y — верх субтитров; tekst_y — середина
 * крупного текста. Свои вставки поверх всего — src/Poverh.tsx.
 */
type Fraza = { id: number; a: number; b: number; tekst: string; kadr: string; krupnost: number; tekst_vid: string; klyuch?: string; perehod?: string; zvuk?: string[]; ot?: number };
const PL = PLAN as unknown as { frazy: Fraza[]; fokus?: [number, number]; sub_y?: number; tekst_y?: number };
const [FX, FY] = PL.fokus ?? [50, 36];
const SUB_Y = PL.sub_y ?? 1330;
const TEKST_Y = PL.tekst_y ?? 1270;
/** ширина крупного текста: справа кнопки Instagram, правее 950 px нельзя (tekst.py), шрифт бывает на 3–4 % шире расчёта */
const TEKST_W = 0.7;
// строка субтитров из трёх длинных слов встаёт в три ряда и уходит под подпись Instagram: такой ряд поднимаем
const RYADY = chunks(words).map((c) => {
  const shir = (s: string) => (70 * 1000 * 1.18) / fitF(s.toUpperCase(), "gBlack", 1000, 9999); // шрифт бренда шире Inter (Montserrat — на 15 %)
  let n = 1, x = 0;
  for (const w of c.ws) {
    const s = shir(w.text);
    if (x && x + 22 + s > W - 280) { n++; x = s; } else x += (x ? 22 : 0) + s;
  }
  return { a: c.a, n };
});
const subY = (t: number) => SUB_Y - Math.max(0, (RYADY.filter((r) => t >= r.a - 0.04).at(-1)?.n ?? 1) - 2) * 86;
const UROVNI = P.temp?.krupnosti ?? TON_SLOVO[tonNow()].krupnosti;
const uroven = (n: number) => UROVNI[Math.min(UROVNI.length, Math.max(1, n || 1)) - 1];
const STYK = STYKI as number[];
const ZAPIS = "clips/zapis.mp4";
const VYREZKA = "clips/zapis-vyrezka.webm";

// фраза начинается на стыке нарезки, если он рядом с её первым словом: картинка и звук меняются в одном кадре
const FR = PL.frazy.map((f, i) => ({ ...f, a0: i === 0 ? 0 : (STYK.filter((s) => s <= f.a + 0.04 && s > f.a - 0.5).at(-1) ?? f.a) }));
const konec = (i: number) => FR[i + 1]?.a0 ?? BODY_END;
const naZapisi = (f: Fraza) => !f.kadr.startsWith("broll:") && f.kadr !== "grafika";

// крупность записи по времени: фразы + стыки внутри фраз; стык без смены крупности = видимый скачок, поэтому крупность меняем сами
const KRUPNO: [number, number][] = (() => {
  const t = [...FR.filter(naZapisi).map((f) => ({ a: f.a0, z: uroven(f.krupnost) })), ...STYK.map((s) => ({ a: s, z: 0 }))].sort((x, y) => x.a - y.a || y.z - x.z);
  const out: [number, number][] = [];
  for (const q of t) {
    const pred = out.at(-1);
    if (pred && q.a - pred[0] < 0.02) continue;
    const styk = STYK.some((s) => Math.abs(s - q.a) < 0.02);
    const z = q.z || pred?.[1] || uroven(1);
    out.push([q.a, pred && styk && Math.abs(z - pred[1]) < 0.01 ? (z > uroven(1) ? uroven(1) : uroven(2)) : z]);
  }
  return out;
})();
const krupno = (t: number) => KRUPNO.filter(([a]) => t >= a - 1e-4).at(-1)?.[1] ?? uroven(1);

const Zapis: React.FC<{ t: number; file?: string }> = ({ t, file = ZAPIS }) => (
  <AbsoluteFill style={{ overflow: "hidden" }}>
    <OffthreadVideo src={staticFile(file)} muted transparent={file === VYREZKA}
      style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${krupno(t)})`, transformOrigin: `${FX}% ${FY}%` }} />
  </AbsoluteFill>
);

// ── текст фразы: мелкое служебное строками до и после ключевого ──
const chisto = (s: string) => s.toLowerCase().replace(/[^0-9a-zа-яёңөүәіұқғһ%$]/g, "");
const vid = (s: string) => s.replace(/[.,!?:;…»«"]+$/g, "").replace(/^[«"]+/, "");
const slova = (i: number): Word[] => words.filter((w) => w.start >= FR[i].a - 0.03 && w.start < (FR[i + 1]?.a ?? 1e9) - 0.03);
function razbor(i: number): { do_: Word[]; key: Word[]; posle: Word[] } {
  const ws = slova(i);
  const kl = (FR[i].klyuch ?? "").split(/\s+/).map(chisto).filter(Boolean);
  for (let s = 0; kl.length && s + kl.length <= ws.length; s++)
    if (kl.every((x, j) => chisto(ws[s + j].text).startsWith(x))) return { do_: ws.slice(0, s), key: ws.slice(s, s + kl.length), posle: ws.slice(s + kl.length) };
  return { do_: ws.slice(0, -1), key: ws.slice(-1), posle: [] };
}
/** слова по строкам не длиннее 16 знаков */
const stroki = (ws: Word[]): Word[][] => {
  const out: Word[][] = [];
  ws.forEach((w) => {
    const r = out.at(-1);
    if (r && [...r, w].map((x) => vid(x.text)).join(" ").length <= 16) r.push(w);
    else out.push([w]);
  });
  return out;
};
const chast = (ws: Word[]): Part[] => ws.map((w) => ({ text: vid(w.text), t: w.start }));

const Krupnoe: React.FC<{ t: number; i: number; y: number; kind: string }> = ({ t, i, y, kind }) => {
  const { do_, key, posle } = razbor(i);
  const kl = key.map((w) => vid(w.text)).join(" ");
  const d = stroki(do_), p = stroki(posle);
  const akcent = kind === "cifra" ? naVideo(B.accent) : undefined;
  const bigW = kl.length <= 3 ? 0.42 : kl.length <= 7 ? 0.6 : TEKST_W;
  const big = fitF(kl, "gBlack", W * bigW, 260);
  const small = Math.min(86, Math.max(58, Math.round(big / 1.8)), ...[...d, ...p].map((r) => fitF(r.map((w) => vid(w.text)).join(" "), "gMed", W * TEKST_W, 86)));
  const out = konec(i);
  const lead = 0.9;
  const vys = (n: number) => n * small * lead;
  const top = y - (vys(d.length + p.length) + big * lead) / 2;
  if (kind === "scramble")
    return (
      <>
        {d.length > 0 && <BigSmall t={t} out={out} y={top} lead={lead} small={small} rows={d.map(chast)} />}
        <ScrambleIn t={t} a={key[0].start} out={out} text={kl} font="gBlack" size={big} y={top + vys(d.length) + (big * lead) / 2} />
        {p.length > 0 && <BigSmall t={t} out={out} y={top + vys(d.length) + big * lead} lead={lead} small={small} rows={p.map(chast)} />}
      </>
    );
  return <BigSmall t={t} out={out} y={top} lead={lead} small={small} bigW={bigW} maxBig={260}
    rows={[...d.map(chast), [{ text: kl, t: key[0].start, big: true, color: akcent }], ...p.map(chast)]} />;
};

const Pechat: React.FC<{ t: number; i: number; y: number }> = ({ t, i, y }) => {
  const r = stroki(slova(i)).map((ws) => ({ text: ws.map((w) => w.text).join(" "), t: ws[0].start, font: "gBold" as const }));
  const size = Math.min(...r.map((q) => fitF(q.text, "gBold", W * TEKST_W, 104)));
  return <TypeOn t={t} a={FR[i].a} b={konec(i)} y={y} lines={r.map((q) => ({ ...q, size }))} />;
};

// ── один план = одна фраза ──
const Plan: React.FC<{ t: number; i: number }> = ({ t, i }) => {
  const f = FR[i];
  const a = f.a0, b = konec(i);
  const key = razbor(i).key;
  const est = has(VYREZKA);
  const zaGolovoi = f.tekst_vid === "behind" && est && naZapisi(f);
  let kadr: React.ReactNode;
  if (f.kadr.startsWith("broll:")) {
    // Б-ролл чуть наезжает: стоячий кадр среди живых выглядит как зависание
    const z = 1 + Math.min(0.06, Math.max(0, t - a) * 0.015);
    kadr = <AbsoluteFill style={{ transform: `scale(${z})` }}><Clip file={f.kadr.slice(6)} a={a} from={f.ot ?? 0} grade="none" /></AbsoluteFill>;
  } else if (f.kadr === "grafika" || !has(ZAPIS)) kadr = <Fon t={t} />;
  else if (f.kadr === "vyrezka" && est) kadr = <><Fon t={t} /><Zapis t={t} file={VYREZKA} /></>;
  else if (zaGolovoi)
    kadr = <BehindText t={t} a={key[0].start} out={b} text={key.map((w) => vid(w.text)).join(" ")} y={400} bg={<Zapis t={t} />} person={<Zapis t={t} file={VYREZKA} />} />;
  else kadr = <Zapis t={t} />;
  const vt = f.tekst_vid;
  const bezTeksta = vt === "build" || vt === "net" || zaGolovoi;
  return (
    <AbsoluteFill>
      {kadr}
      {/* низ темнее, под крупным текстом — сильнее: белое читается и на белой рубашке */}
      {f.kadr !== "grafika" && has(ZAPIS) && vt !== "net" && (
        <AbsoluteFill style={{ background: `linear-gradient(180deg, rgba(0,0,0,0) 44%, rgba(0,0,0,${bezTeksta ? 0.42 : 0.56}) ${bezTeksta ? 72 : 62}%, rgba(0,0,0,0.5) 100%)` }} />
      )}
      {vt === "type" && <Pechat t={t} i={i} y={f.kadr === "grafika" ? H * 0.46 : TEKST_Y} />}
      {!bezTeksta && vt !== "type" && <Krupnoe t={t} i={i} kind={vt} y={f.kadr === "grafika" ? H * 0.46 : TEKST_Y} />}
    </AbsoluteFill>
  );
};

// субтитры молчат там, где фраза подана крупно
const HIDE: [number, number][] = FR.flatMap((f, i) => (f.tekst_vid === "build" || (f.tekst_vid === "behind" && has(VYREZKA) && naZapisi(f)) ? [] : [[f.a0, konec(i)] as [number, number]]));

const FAIL: Record<string, string> = { klik: "click", udar: "hit" };
const ZVUKI: Cue[] = (() => {
  const pik = (n: string, d: number) => P.pak?.sfxPik?.[n] ?? d;
  let v = 0;
  return FR.flatMap((f, i) =>
    (f.zvuk ?? []).map((z): Cue => {
      const n = z === "vzhuh" ? `whoosh${(v++ % 3) + 1}` : FAIL[z] ?? z;
      // вжух и щелчок — на склейку, остальное — на ключевое слово фразы
      const t = z === "vzhuh" || z === "klik" || z === "zatvor" ? f.a0 : f.klyuch ? razbor(i).key[0].start : f.a;
      return [Math.max(0, t - pik(n, z === "vzhuh" ? 0.1 : 0.02)), n, z === "udar" ? 2 : z === "klik" ? -12 : -5, pik(n, 0) + 1.2];
    })
  );
})();

export const Zhivoe: React.FC = () => {
  const ready = useFonts();
  const t = useCurrentFrame() / FPS;
  const i = Math.max(0, FR.filter((f) => t >= f.a0 - 1e-4).length - 1);
  const f = FR[i], sled = FR[i + 1];
  let plan = <Plan t={t} i={i} />;
  if (f.perehod === "pull") plan = <PullIn t={t} a={f.a0}>{plan}</PullIn>;
  if (f.perehod === "push") plan = <PullIn t={t} a={f.a0} from={1.25} d={0.13}>{plan}</PullIn>;
  if (sled?.perehod === "push") plan = <PushCut t={t} a={sled.a0}>{plan}</PushCut>;
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {ready && t < BODY_END && plan}
      {ready && t < BODY_END && <Subs t={t} y={subY(t)} hide={HIDE} />}
      {FR.map((q, j) => (q.perehod === "flash" || q.perehod === "cold" ? <Flash key={j} t={t} a={q.a0} kind={q.perehod === "cold" ? "cold" : "flare"} /> : null))}
      <Poverh />
      {CTA && (
        <Sequence from={Math.round(BODY_END * FPS)} layout="none">
          <AbsoluteFill>
            <OffthreadVideo src={staticFile(CTA.video)} muted style={{ width: "100%", height: "100%" }} />
          </AbsoluteFill>
        </Sequence>
      )}
      <Handle />
      <Sound cues={ZVUKI} />
    </AbsoluteFill>
  );
};
