"""Звуки плана и музыка — в ролик одной командой.

  python3 -I инструменты/zvuki.py ДВИЖОК                        эффекты, которые просит src/plan.json, → public/sfx
  python3 -I инструменты/zvuki.py ДВИЖОК --muzyka НОМЕР|ФАЙЛ    ещё и музыка → public/music.wav, включает её в settings.ts
  python3 -I инструменты/zvuki.py ДВИЖОК --bez-muzyki           выключить музыку

Вжухи, удар и клик recept.py уже берёт из пака; чего не хватает — по одному файлу с Mixkit (бесплатно, коммерция можно).
НОМЕР трека — из библиотеки (musiclib.py fetch … → музыка/каталог.json). Музыка выравнивается к −16 LUFS, в ролике звучит на 15 LU тише
голоса (REEL.musicDb). Без этой команды эффекты плана молчат, а рендер об этом не предупреждает.
"""
import argparse, json, pathlib, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _env  # noqa: E402

_env.v_okruzhenii("numpy")
import numpy as np  # noqa: E402

# имя в плане → файлы, которые ждёт движок
PLAN = {"vzhuh": ["whoosh1", "whoosh2", "whoosh3"], "klik": ["click"], "udar": ["hit"]}
# файл → номер на Mixkit, сколько секунд брать
MIXKIT = {"whoosh1": (1490, 1.7), "whoosh2": (1472, 0.9), "whoosh3": (1473, 0.9), "hit": (3057, 1.8), "click": (1117, 0.2), "pop": (2358, 0.5),
          "zatvor": (1133, 0.3), "tap": (2585, 0.6), "rayzer": (790, 1.9), "revers": (1092, 1.8), "pechat": (1125, 0.2)}
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


def zvuk(f):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.abs(np.frombuffer(r, np.int16).astype(float)) / 32768


def effekty(dv):
    sfx = dv / "public" / "sfx"
    sfx.mkdir(parents=True, exist_ok=True)
    plan = dv / "src" / "plan.json"
    nado = {"whoosh1", "whoosh2", "whoosh3", "hit", "click"}
    if plan.exists():
        for f in json.loads(plan.read_text(encoding="utf-8")).get("frazy", []):
            for z in f.get("zvuk") or []:
                nado.update(PLAN.get(z, [z]))
    net, novye = [], []
    with tempfile.TemporaryDirectory() as t:
        for imya in sorted(nado):
            dst = sfx / f"{imya}.wav"
            if dst.exists():
                continue
            if imya not in MIXKIT:
                net.append(imya)
                continue
            nomer, dlina = MIXKIT[imya]
            try:
                url = f"https://assets.mixkit.co/active_storage/sfx/{nomer}/{nomer}-preview.mp3"
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                    pathlib.Path(t, "z.mp3").write_bytes(r.read())
            except OSError as e:
                net.append(f"{imya} ({e})")
                continue
            w = pathlib.Path(t, "z.wav")
            ff("-i", f"{t}/z.mp3", "-af", f"silenceremove=start_periods=1:start_threshold=-45dB,atrim=0:{dlina},areverse,afade=t=in:d=0.06,areverse,"
               "aformat=channel_layouts=stereo:sample_rates=48000", w)
            ff("-i", w, "-af", f"volume={-1 - 20 * np.log10(max(zvuk(w).max(), 1e-4)):.1f}dB", dst)
            novye.append(imya)
    # где у звука самое громкое место: по нему он встаёт на склейку
    rec = dv / "src" / "recept.json"
    if novye and rec.exists():
        R = json.loads(rec.read_text(encoding="utf-8"))
        piki = R.setdefault("pick", {}).setdefault("pak", {}).setdefault("sfxPik", {})
        for imya in novye:
            piki[imya] = round(float(np.convolve(zvuk(sfx / f"{imya}.wav"), np.ones(480), "same").argmax()) / 48000, 3)
        rec.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✓ эффекты:", ", ".join(sorted(x.stem for x in sfx.glob("*.wav"))))
    if net:
        print("! промолчат:", ", ".join(net), "— положи свой файл public/sfx/<имя>.wav")


def muzyka(dv, trek):
    f = pathlib.Path(trek)
    if not f.exists():
        kat = _env.lib() / "музыка" / "каталог.json"
        K = json.loads(kat.read_text(encoding="utf-8")) if kat.exists() else {}
        if trek not in K:
            sys.exit(f"✗ трека «{trek}» нет. " + ("В библиотеке: " + "; ".join(f"{k} — {v['name']} ({v['page']})" for k, v in list(K.items())[:12]) if K
                                                   else "Библиотека пустая: musiclib.py fetch mood/calm ambient"))
        f = kat.parent / K[trek]["file"]
    golos = dv / "public" / "voice.wav"
    if not golos.exists():
        sys.exit(f"✗ нет голоса {golos}: сначала нарезка (rezka.py rez) или озвучка")
    n = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(golos)], capture_output=True, text=True).stdout) + 15
    ff("-stream_loop", -1, "-i", f, "-t", f"{n:.2f}", "-af", "loudnorm=I=-16:TP=-2:LRA=7,highpass=f=70,equalizer=f=2000:t=q:w=1:g=-5", "-ar", 48000, "-ac", 2, dv / "public" / "music.wav")
    vkl(dv, True)
    print(f"✓ музыка: {f.name}")


def vkl(dv, da):
    s = dv / "src" / "settings.ts"
    t = s.read_text(encoding="utf-8")
    t2 = re.sub(r"(\bmusic:\s*)(true|false)(,\s*//)", rf"\g<1>{'true' if da else 'false'}\3", t, count=1)
    if t2 == t and f"music: {'true' if da else 'false'}," not in t:
        sys.exit(f"✗ в {s} не нашёл строку «music: …» — поставь руками")
    s.write_text(t2, encoding="utf-8")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("dvizhok")
ap.add_argument("--muzyka")
ap.add_argument("--bez-muzyki", action="store_true")
a = ap.parse_args()
DV = pathlib.Path(a.dvizhok).resolve()
DV = DV / "движок" if (DV / "движок").exists() else DV
if not (DV / "src").exists():
    sys.exit(f"✗ {DV} — не движок ролика: нужна папка «движок» из папки ролика")
effekty(DV)
if a.muzyka:
    muzyka(DV, a.muzyka)
elif a.bez_muzyki:
    vkl(DV, False)
    print("музыка выключена")
elif not (DV / "public" / "music.wav").exists():
    print("музыки нет: выбери трек (musiclib.py audition) и повтори с --muzyka НОМЕР")
