"""Плотный лист кадров для проверки ИИ-клипа на брак (третья рука, «плывущее» лицо, пропавший предмет).

  python3 -I brak.py КЛИП.mp4                    # 18 кадров на весь клип -> КЛИП_брак.jpg
  python3 -I brak.py КЛИП.mp4 --n 27 --ot 1 --do 4
  python3 -I brak.py РОЛИК.mp4 --okno 6          # готовый ролик: лист на каждые 6 с по 27 кадров -> РОЛИК_брак_NN.jpg

Брак ИИ живёт 3–5 кадров, лист «кадр в секунду» его пропускает. Что искать на листе — `брак-ии.md`.
Нужен ffmpeg (из .venv навыка или системный). Если ffmpeg без drawtext, таймкоды на лист не рисуются:
секунду каждой ячейки (слева направо, сверху вниз, с 1) печатает JSON — поле yacheyka_sek.
"""
import argparse, json, math, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import _env  # noqa: E402,F401  ffmpeg и node из .venv движка: на чистом компьютере других нет

COLS = 9
FONTS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if not exe:
        sys.exit("нет ffmpeg: активируй .venv навыка (source .venv/bin/activate) или поставь ffmpeg")
    return exe


def dlina(ff, video):
    out = subprocess.run([ff, "-hide_banner", "-i", str(video)], capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    sys.exit(f"не читается длина: {video}")


def est_drawtext(ff):
    """Homebrew-ffmpeg часто собран без freetype: тогда таймкоды не рисуем, а печатаем картой ячеек."""
    out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return " drawtext " in out


def list_kadrov(ff, video, out, n, t0, t1, podpisi):
    span = max(0.1, t1 - t0)
    rows = math.ceil(n / COLS)
    metka = ""
    if podpisi:
        font = next((f for f in FONTS if pathlib.Path(f).exists()), None)
        metka = ("drawtext=" + (f"fontfile='{font}':" if font else "")
                 + "text='%{pts\\:hms\\:" + f"{t0:.3f}" + "}':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6,")
    vf = f"fps={n}/{span:.3f},scale=220:-2," + metka + f"tile={COLS}x{rows}:padding=4:color=black"
    p = subprocess.run([ff, "-hide_banner", "-y", "-ss", f"{t0:.3f}", "-t", f"{span:.3f}", "-i", str(video),
                        "-vf", vf, "-frames:v", "1", "-q:v", "3", str(out)], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(p.stderr[-1500:])
    # ячейка k (слева направо, сверху вниз, с 1) -> секунда ролика
    karta = {k + 1: round(t0 + (k + 0.5) * span / n, 2) for k in range(n)}
    return {"list": str(out), "ot": round(t0, 2), "do": round(t1, 2), "yacheyka_sek": karta}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--n", type=int, default=None, help="кадров на лист (клип 18, окно 27)")
    ap.add_argument("--ot", type=float, default=0.0, help="с какой секунды")
    ap.add_argument("--do", type=float, default=None, help="до какой секунды")
    ap.add_argument("--okno", type=float, default=None, help="готовый ролик: длина окна в секундах (обычно 6)")
    a = ap.parse_args()

    ff = ffmpeg()
    podpisi = est_drawtext(ff)
    video = pathlib.Path(a.video).resolve()
    dur = dlina(ff, video)
    t1 = min(a.do, dur) if a.do else dur - 0.05
    listy = []
    if a.okno:
        n = a.n or 27
        t, i = a.ot, 1
        while t < t1 - 0.2:
            konec = min(t + a.okno, t1)
            listy.append(list_kadrov(ff, video, video.with_name(f"{video.stem}_брак_{i:02d}.jpg"), n, t, konec, podpisi))
            t, i = konec, i + 1
    else:
        listy.append(list_kadrov(ff, video, video.with_name(f"{video.stem}_брак.jpg"), a.n or 18, a.ot, t1, podpisi))
    print(json.dumps({"video": str(video), "dlina": round(dur, 2), "tajmkody_na_liste": podpisi, "listy": listy}, ensure_ascii=False))


if __name__ == "__main__":
    main()
