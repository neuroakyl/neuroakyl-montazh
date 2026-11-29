// node render-kuski.mjs 752-801,950-1016 [insta,link]
// Перерендер только изменённых кусков 4K и вклейка в готовые ../out-<версия>.mp4 без перекодирования.
// Границы «с-по» — номера кадров, обе ОБЯЗАНЫ быть ключевыми кадрами готового файла («по» не входит).
// Звук не трогается: годится только для правок картинки. Настройки кодирования — как в render2.mjs.
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const [spec, list = "insta,link"] = process.argv.slice(2);
if (!spec) { console.error("node render-kuski.mjs 752-801,950-1016 [insta,link]"); process.exit(1); }
const R = spec.split(",").map((x) => x.split("-").map(Number));
const VYBOR = path.resolve("src/vybor.json");
const orig = fs.readFileSync(VYBOR, "utf-8");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "kuski-"));
const OPT = { codec: "h264", crf: 17, concurrency: 3, timeoutInMilliseconds: 180000, imageFormat: "jpeg", jpegQuality: 100, scale: 2, chromiumOptions: { gl: "angle" }, muted: true };
const t0 = Date.now();
const log = (s) => console.log(`${((Date.now() - t0) / 1000).toFixed(0).padStart(4)} с  ${s}`);
const kadry = (f) => parseInt(execFileSync("ffprobe", ["-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", f]).toString().trim());

try {
  for (const v of list.split(",")) {
    const src = path.resolve(`../out-${v}.mp4`);
    const total = kadry(src);
    fs.writeFileSync(VYBOR, JSON.stringify({ cta: v, music: true, stem: "all" }) + "\n");
    const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public"), outDir: path.join(tmp, `bundle-${v}`) });
    const composition = await selectComposition({ serveUrl, id: "Reel" });
    if (composition.durationInFrames !== total) throw new Error(`${v}: длина изменилась (${total} → ${composition.durationInFrames}) — нужен полный рендер`);

    // режем готовый файл по всем границам кусков
    const cuts = [...new Set(R.flat())].filter((f) => f > 0 && f < total).sort((a, b) => a - b);
    execFileSync("ffmpeg", ["-v", "error", "-y", "-i", src, "-c", "copy", "-an", "-f", "segment", "-segment_frames", cuts.join(","),
      "-reset_timestamps", "1", path.join(tmp, `${v}-%03d.mp4`)]);
    const starts = [0, ...cuts];
    const parts = [];
    for (let i = 0; i < starts.length; i++) {
      const a = starts[i], b = starts[i + 1] ?? total;
      const old = path.join(tmp, `${v}-${String(i).padStart(3, "0")}.mp4`);
      if (kadry(old) !== b - a) throw new Error(`${v}: кусок ${a}-${b} вырезан неровно (${kadry(old)} кадров) — граница не ключевой кадр`);
      if (!R.some(([x, y]) => a >= x && b <= y)) { parts.push(old); continue; }
      const nov = path.join(tmp, `${v}-new-${a}.mp4`);
      await renderMedia({ ...OPT, serveUrl, composition, outputLocation: nov, frameRange: [a, b - 1] });
      log(`${v}: перерендерен ${a}-${b}`);
      parts.push(nov);
    }
    const lst = path.join(tmp, `list-${v}.txt`);
    fs.writeFileSync(lst, parts.map((f) => `file '${f}'`).join("\n") + "\n");
    const out = path.join(tmp, `out-${v}.mp4`);
    execFileSync("ffmpeg", ["-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out]);
    if (kadry(out) !== total) throw new Error(`${v}: после склейки ${kadry(out)} кадров вместо ${total}`);
    fs.copyFileSync(out, src);
    log(`готово ${v}: ${total} кадров`);
  }
} finally {
  fs.writeFileSync(VYBOR, orig);
  fs.rmSync(tmp, { recursive: true, force: true });
}
