// Место и размер субтитров + страховка темпа Б-роллов (правка Бобби 29.11.2026, ролики K01–K05; эталоны — наши 79 и 82, донор Kels AI).
// SKILL.md: «Субтитры в сплите — на шве», «Б-роллы не мельтешат». Подключать в Reel.tsx ролика, проверять стоп-кадрами (stills.mjs).
//
// 1. Размер: ОДИН потолок крупного на весь ролик (Montserrat/Inter 800–900 ≈ 88–100 px при ширине 1080; узкий Oswald — до ~96–100
//    по той же видимой массе), мелкое — не меньше 0,73 крупного. Крупные цифры-счётчики — не больше ~170 px.
// 2. Место: сплит (Б-ролл сверху, лицо снизу) — блок стоит НА шве (низ блока над линией шва), лицо опущено так, чтобы макушка
//    по худшему случаю (наезды, толчки, scale «боковых» кусков) была ниже блока; полный Б-ролл — по кадру сцены, один раз на сцену:
//    главное снизу — текст выше, главное сверху — ниже; яркое главное (огонь, вспышка) под текст не ставить.
// 3. Темп: план и половины swap — от ~1,5 с; любые два видимых скачка кадра (склейка, swap, скачок крупности cuts) — не ближе 1,0 с.
//    Лучше убрать кадр, чем ускорять; клипу не хватает длины — playbackRate 0,75–0,85, а не стоп-кадр.

// 4. Ширина: ниже 45 % высоты (шов сплита туда попадает) справа кнопки Instagram — центрированная строка не шире W_SHOV,
//    считать и для крупного, и для длинной мелкой строки (иначе proverka.py не даст сдать уже после 4K-рендера).

export const SUB = { CAP: 92, SMALL_MIN: 0.73, NUM_MAX: 170, W_SHOV: 765 } as const;

/** мелкое по крупному: не меньше 0,73 */
export const melkoe = (cap: number = SUB.CAP) => Math.round(cap * SUB.SMALL_MIN);

/** верх блока высотой h, который стоит на шве splitY (низ блока на gap px выше линии шва) */
export const naShve = (splitY: number, h: number, gap = 14) => splitY - gap - h;

/**
 * Макушка в кадре по худшему случаю. headRaw — макушка в кадре лица 1080×1920 (замерить по стоп-кадру куска, не на глаз),
 * faceTop — где начинается окно лица (шов), faceOff — на сколько видео лица поднято вверх внутри окна, origin — точка зума LitsoVid
 * по вертикали в px (0,34·1920 ≈ 653), maxScale — потолок крупности + толчок (фронт ≈1,19, бок ≈1,31 в «динамичном»),
 * extra — доп. scale «боковых» кусков и его origin (например [1.28, 576]).
 */
export const makushka = (headRaw: number, faceTop: number, faceOff: number, maxScale: number, origin = 653, extra?: [number, number]) => {
  let y = origin - (origin - headRaw) * maxScale;
  if (extra) y = extra[1] - (extra[1] - y) * extra[0];
  return faceTop + y - faceOff;
};

export type TempPlan = { id: string; a: number; b: number; swapAt?: number; cuts?: number[]; face?: boolean; cont?: boolean };
/**
 * Страховка темпа: бросает ошибку (рендер падает), если план/половина swap короче minPlan (лицо — minFace),
 * или два видимых скачка ближе minJump. cont — план продолжает тот же клип предыдущего (смена только снизу) — считается вместе с ним.
 */
export const tempStrahovka = (pl: TempPlan[], minPlan = 1.45, minFace = 1.0, minJump = 0.99) => {
  pl.forEach((p, i) => {
    const parts = p.swapAt ? [p.swapAt - p.a, p.b - p.swapAt] : [p.b - p.a];
    if (p.cont && i) parts[0] += pl[i - 1].b - pl[i - 1].a;
    const next = pl[i + 1];
    if (!(next?.cont)) parts.forEach((d) => { if (d < (p.face ? minFace : minPlan)) throw new Error(`план ${p.id}: кадр ${d.toFixed(2)} с — мельтешит (≥${p.face ? minFace : minPlan} с)`); });
    const j = [p.a, ...(p.cuts ?? []).filter((x) => x > p.a + 0.01 && x < p.b - 0.01), ...(p.swapAt ? [p.swapAt] : []), p.b].sort((x, y) => x - y);
    j.slice(1).forEach((x, k) => { if (x - j[k] < minJump) throw new Error(`план ${p.id}: скачки ${j[k].toFixed(2)} и ${x.toFixed(2)} ближе ${minJump} с`); });
  });
};
