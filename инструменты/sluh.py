#!/usr/bin/env python3
"""Слух: речь → слова с точным временем, прямо на компьютере. Кыргызский, русский и вперемешку. Без ключей и денег, запись никуда не уходит.

  python3 -I инструменты/sluh.py postavit [--bez-modeli]             поставить (один раз, около 3 ГБ, нужен Wi-Fi)
  python3 -I инструменты/sluh.py slova ЗАПИСЬ -o words.json          слова со временем: [{"text","start","end","pause_after"?}]
  python3 -I инструменты/sluh.py slova ЗАПИСЬ --tekst сценарий.txt -o words.json   написание из сценария, время из записи (озвучка, аватар)
  python3 -I инструменты/sluh.py est                                 стоит или нет (код 0 / 1)

Модель — GigaAM Multilingual (github.com/salute-developers/GigaAM, лицензия MIT), версия закреплена. Пишет строчными и без знаков:
заглавные, запятые и дефисы ставит Claude в файле фраз (живая-запись.md) или берёт из сценария (--tekst).
Почему не Whisper: кыргызского он не знает и выдаёт мусор. Почему не Gemini: время слов у него отстаёт до 1,8 с.
Обрыв установки не страшен: запусти ещё раз, готовое не качается заново. Своё окружение — ~/.claude/sluh, систему не трогает.
"""
import argparse, difflib, json, os, pathlib, platform, re, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
WIN = platform.system() == "Windows"
SLUH = pathlib.Path.home() / ".claude" / "sluh"
VENV = SLUH / ".venv"
PY = VENV / ("Scripts/python.exe" if WIN else "bin/python")
METKA = SLUH / "gotov"  # ставится последней строкой установки: папка есть, а «слух» недоставлен — не считается
VENV_BIN = ROOT / ".venv" / ("Scripts" if WIN else "bin")
MODEL = "multilingual_large_ctc"
KOD = "gigaam @ https://github.com/salute-developers/GigaAM/archive/7447938d791c4f3e643386ee22c33777004293a5.zip"
KUSOK = 22.0  # секунд в куске: модель держит до 25

for s in (sys.stdout, sys.stderr):  # Windows-консоль в cp1251 не роняет вывод с ✓ и кыргызскими буквами
    try:
        s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def est():
    return PY.exists() and METKA.exists()


def kak_postavit():
    return (f"«слух» не поставлен (расшифровка речи, один раз, около 3 ГБ, нужен Wi-Fi). Поставить: "
            f"{'py' if WIN else 'python3'} -I \"{pathlib.Path(__file__).resolve()}\" postavit")


def prog(n):
    """ffmpeg из окружения монтажа раньше системного: на чистом компьютере другого нет."""
    return shutil.which(n, path=str(VENV_BIN) + os.pathsep + os.environ.get("PATH", "")) or sys.exit(f"✗ нет {n}: сначала поставь монтаж (install.py)")


def okruzhenie():
    # модель сама зовёт ffmpeg по имени: без этой строки на чистом маке она падает
    return {**os.environ, "PATH": str(VENV_BIN) + os.pathsep + os.environ.get("PATH", ""), "PYTHONUTF8": "1"}


def postavit(a):
    if platform.system() == "Darwin" and platform.machine() != "arm64" and "ARM64" not in platform.version():
        sys.exit("✗ «слух» работает на Mac с процессором Apple (M1 и новее). На этом маке кыргызскую речь расшифровывает Gemini: "
                 "текст — от него, время слов — инструменты/words_vad.py")
    if est() and not a.zanovo:
        print("✓ слух уже стоит"); return

    def run(kom, chto):
        print("…", chto, flush=True)
        for raz in (1, 2, 3):
            if subprocess.run([str(k) for k in kom], env=okruzhenie()).returncode == 0:
                print("✓", chto, flush=True); return
            print(f"  не вышло, попытка {raz} из 3", flush=True)
        sys.exit(f"✗ {chto}: проверь интернет и запусти ещё раз — готовое не качается заново")

    SLUH.mkdir(parents=True, exist_ok=True)
    nado = 8e9
    if shutil.disk_usage(SLUH).free < nado:
        sys.exit("✗ мало места на диске: нужно хотя бы 8 ГБ свободных")
    inst = SLUH / ".uv"

    def uv():
        return next((p for p in inst.rglob("uv.exe" if WIN else "uv") if p.is_file()), None) if inst.exists() else None

    if not uv():  # uv сам приносит нужный Python, системный не трогаем
        run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--upgrade", "--target", inst, "uv"], "установщик uv")
    if not PY.exists():
        run([uv(), "venv", "-q", "--python", "3.13", VENV], "Python 3.13 в отдельной папке")
    run([uv(), "pip", "install", "-q", "--python", PY, "torch==2.9.1", "torchaudio==2.9.1", KOD], "движок распознавания")
    if a.bez_modeli:
        run([PY, "-c", "import gigaam, torch"], "проверка")
    else:
        run([PY, "-c", f"import gigaam; gigaam.load_model('{MODEL}')"], "модель речи, 2,3 ГБ")
    METKA.write_text(KOD + "\n", encoding="utf-8")
    print("СЛУХ ГОТОВ")


def _model(wavy, vyhod):
    """Запускается внутри окружения «слуха»: список кусков [[файл, сдвиг], …] → слова."""
    import gigaam
    model, sl = gigaam.load_model(MODEL), []
    for f, sdvig in json.loads(pathlib.Path(wavy).read_text(encoding="utf-8")):
        r = model.transcribe(f, word_timestamps=True)
        sl += [{"text": w.text, "start": round(w.start + sdvig, 3), "end": round(w.end + sdvig, 3)} for w in r.words or []]
    pathlib.Path(vyhod).write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")


def raspoznat(zapis):
    """Файл со звуком → [{"text","start","end"}] в секундах записи."""
    if not est():
        sys.exit("✗ " + kak_postavit())
    if not pathlib.Path(zapis).is_file():
        sys.exit(f"✗ нет файла: {zapis}")
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        r = subprocess.run([prog("ffmpeg"), "-y", "-v", "error", "-i", str(zapis), "-vn", "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", "16000", wav], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            sys.exit(f"✗ в файле нет звука или он не читается: {r.stderr.strip()[:200]}")
        dl = (os.path.getsize(wav) - 44) / 32000
        e = subprocess.run([prog("ffmpeg"), "-hide_banner", "-i", wav, "-af", "silencedetect=noise=-35dB:d=0.3", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        tochki = [(float(x) + float(y)) / 2 for x, y in zip(re.findall(r"silence_start: ([\d.]+)", e), re.findall(r"silence_end: ([\d.]+)", e))]
        kuski, t = [], 0.0
        while dl - t > KUSOK:  # длинное режем по паузам, чтобы не порвать слово
            k = [x for x in tochki if t + 3 < x <= t + KUSOK]
            kuski.append((t, k[-1] if k else t + KUSOK)); t = kuski[-1][1]
        kuski.append((t, dl))
        spisok = []
        for i, (x, y) in enumerate(kuski):
            f = os.path.join(tmp, f"k{i}.wav")
            subprocess.run([prog("ffmpeg"), "-y", "-v", "error", "-i", wav, "-ss", f"{x:.2f}", "-to", f"{y:.2f}", f], check=True)
            spisok.append([f, x])
        zad, out = os.path.join(tmp, "zad.json"), os.path.join(tmp, "out.json")
        pathlib.Path(zad).write_text(json.dumps(spisok), encoding="utf-8")
        if subprocess.run([str(PY), "-I", os.path.abspath(__file__), "_model", zad, out], env=okruzhenie()).returncode:
            sys.exit("✗ «слух» упал. Переустановить: sluh.py postavit --zanovo")
        sl = json.loads(pathlib.Path(out).read_text(encoding="utf-8"))
    if not sl:
        sys.exit("✗ речи не слышно: проверь, есть ли голос в записи")
    return sl


def chisto(s):
    return re.sub(r"[^\w]", "", s.lower().replace("ё", "е"))


def polozhit(tekst, slova):
    """Слова сценария на услышанное время. Сравниваем буквы, а не слова: «ата-энелер» в тексте — одно слово, на слух — два,
    а цифры («20 000») на слух — слова, их время берём между соседями. Возвращает (слова, доля совпавших)."""
    vid = [w for w in tekst.split() if chisto(w)]
    if not vid:
        sys.exit("✗ в файле текста нет слов")
    b, bt = "", []
    for w in slova:
        s = chisto(w["text"]); d = (w["end"] - w["start"]) / max(1, len(s))
        for i, c in enumerate(s):
            b += c; bt.append((w["start"] + i * d, w["start"] + (i + 1) * d))
    a, hoz = "", []
    for n, w in enumerate(vid):
        s = chisto(w); a += s; hoz += [n] * len(s)
    para = {}
    for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(m.size):
            para.setdefault(hoz[m.a + k], []).append(bt[m.b + k])
    out, sovpalo = [], 0
    for n, w in enumerate(vid):
        t = para.get(n, [])
        horosho = len(t) >= max(1, round(len(chisto(w)) * 0.5))
        sovpalo += horosho
        out.append({"text": w, "start": t[0][0] if horosho else None, "end": t[-1][1] if horosho else None})
    konec = slova[-1]["end"]
    i = 0
    while i < len(out):  # несовпавшие подряд делят место между соседями
        if out[i]["start"] is not None:
            i += 1; continue
        j = i
        while j < len(out) and out[j]["start"] is None:
            j += 1
        lo = out[i - 1]["end"] if i else slova[0]["start"]
        hi = out[j]["start"] if j < len(out) else konec
        sh = max(0.0, hi - lo) / (j - i)
        for k in range(i, j):
            out[k]["start"], out[k]["end"] = lo + sh * (k - i), lo + sh * (k - i + 1)
        i = j
    pred = 0.0
    for w in out:
        w["start"] = round(max(w["start"], pred), 3); w["end"] = round(max(w["end"], w["start"] + 0.06), 3); pred = w["end"]
    return out, sovpalo / len(vid)


def s_pauzami(sl):
    for w, d in zip(sl, sl[1:]):
        p = round(d["start"] - w["end"], 3)
        if p >= 0.15:
            w["pause_after"] = p
    return sl


def slova(a):
    sl = raspoznat(a.zapis)
    if a.tekst:
        f = pathlib.Path(a.tekst)
        sl, dolya = polozhit(f.read_text(encoding="utf-8-sig") if f.is_file() else a.tekst, sl)
        print(f"текст лёг на запись: совпало {dolya:.0%} слов" + ("" if dolya >= 0.7 else " — мало: похоже, текст не от этой записи, сверь"))
    pathlib.Path(a.o).write_text(json.dumps(s_pauzami(sl), ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"✓ {len(sl)} слов, {sl[-1]['end']:.1f} с → {a.o}")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "_model":
        return _model(sys.argv[2], sys.argv[3])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    S = ap.add_subparsers(dest="cmd", required=True)
    p = S.add_parser("postavit"); p.add_argument("--bez-modeli", action="store_true"); p.add_argument("--zanovo", action="store_true"); p.set_defaults(fn=postavit)
    p = S.add_parser("slova"); p.add_argument("zapis"); p.add_argument("-o", default="words.json"); p.add_argument("--tekst"); p.set_defaults(fn=slova)
    p = S.add_parser("est"); p.set_defaults(fn=lambda a: (print("слух стоит" if est() else kak_postavit()), sys.exit(0 if est() else 1)))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
