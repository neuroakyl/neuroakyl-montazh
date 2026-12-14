import V from "./vybor.json";
import K from "./konc.json";
// Версия рендера — src/vybor.json (пишет render2.mjs): cta "insta" | "link", music, stem "all" | "voice" | "music" | "sfx".
export const VYBOR = V as { cta: "insta" | "link"; music: boolean; stem: "all" | "voice" | "music" | "sfx" };
// Что есть у ролика. Включай, когда файл положен в public/ (иначе рендер упадёт на отсутствующем файле).
export const REEL = {
  voice: false, // public/voice.wav — голос (golos.py кладёт в assets/voice.wav, скопируй сюда)
  music: false, // public/music.wav — подложка (из библиотеки musiclib.py)
  musicDb: -15, // музыка на 15 LU тише голоса (SKILL.md «Музыка — на 15 LU тише голоса»)
};

// Готовая концовка с призывом — видео со своим звуком (голос и эффекты), вклеивается после тела (две версии: insta и link).
// Файлы public/end-insta.mp4, public/end-link.mp4 и длины в src/konc.json кладёт скрипт концовок автора
// (у Бобби — `_концовка-в/postavit.py`, образ по очереди). konc.json с длиной 0 — ролик без концовки.
// Музыка ролика продолжается под концовкой до конца (sound.tsx); у концовки своей музыки нет.
export type EndCfg = { video: string; len: number };
const KONC = K as { obraz: string | null; insta: number; link: number };
export const CTA: EndCfg | null = KONC[VYBOR.cta] > 0 ? { video: `end-${VYBOR.cta}.mp4`, len: KONC[VYBOR.cta] } : null;
