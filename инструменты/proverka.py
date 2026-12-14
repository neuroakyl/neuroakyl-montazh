"""Проверка готового ролика перед сдачей — то, что можно мерить кодом, без глаз.

  python3 -I proverka.py ВИДЕО.mp4 [--src ПАПКА_src] [--telo body.mp4]

Что ловит:
  ОШИБКА  дешёвые звуки в public/sfx и public/pak ролика: яркий тональный звон (колокольчик, монетка, shimmer);
  ОШИБКА  клип в public/clips не в частоте ролика (HeyGen 25 к/с при ролике 30) — кадры повторяются, лицо дёргается;
  ОШИБКА  в сценах меньше 3 приёмов ядра трендового монтажа (разбор 22 эталонов 25.10: мелкое+огромное, слово из размытия,
          отъезд-склейка, текст за спикером, пример-вырезка вперёд, вспышка со свушем) — Бобби 27.11;
  ОШИБКА  нет плана монтажа src/plan.json или он не проходит plan.py proverka (Бобби 27.11: сначала план, потом сцены).
          Ролик БЕЗ аватара (faceless 3D, 101–108: нет кусков лица, файлов аватара и сцен с аватаром) вместо плана под лицо проходит
          проверку плана шотов (shots.py: дыры, хвост без картинки, нет рендера шота) — ложной «нет плана монтажа» там больше нет;
  ОШИБКА  код новее рендера (svezhest_koda): файл в --src изменён позже body.mp4 (или самого видео) — правка не попала в видео,
          перерендерь (ролик 107, 06.12: правка субтитров не попала в body.mp4, увидел только критик). --prinyat это не обходит;
  замечание  плашка с крупными словами гасит субтитры (bigActive), а голос под ней говорит слова, которых в плашке нет — без звука
          не прочесть (ролик 107: хук «кемени тоодон ашырышат» гас под плашкой «300 М»);
  ОШИБКА  лицо аватара застыло (freezedetect по области лица у каждого куска из src/litso.json, порог 0,12 с) — обычно стык
          «лицо → Б-ролл»: клип дотянут стоп-кадром или переход держит лицо дольше живого клипа (Бобби 26.11, ролик 74);
  ОШИБКА  чёрные кадры посреди ролика (blackdetect ≥1 кадра): дыра между планами — план кончился на vyhod()/слове,
          следующий начался со слова позже, или граница округлилась не в тот кадр (ролик 82, критик 29.11: 7 вспышек чёрного);
  замечание  громкость ролика не −14 LUFS ±1 или true peak выше −1 dBFS;
  + tekst.py (аудит 24.11): ОШИБКА текст под интерфейсом Instagram, стоп-кадр перед концовкой; замечания — мелкий текст,
    дубль плашки и субтитра, чужой текст/вотермарка, исходник растянут больше чем в 1,5 раза.
Стиль Kels AI (src/stil.json = {"stil": "kels-ai"}): приёмы ядра и план монтажа не проверяются — план там сам донор.
Ритм и «мёртвые кадры» здесь не меряем: пороги из свода 765 роликов отозваны 26.11.2026 (Бобби: эталоны негодные).
Новые пороги — только из ручных эталонов Бобби, разобранных покадрово (референсы/ручной-отбор).
src ищется сам: рядом с видео (движок/src) или ./src. deliver.py вызывает проверку перед сдачей: при ОШИБКАХ ролик не сдаётся.
"""
import json, pathlib, re, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # tekst.py рядом; при python3 -I папка скрипта не в пути
import _env  # noqa: E402,F401  ffmpeg из .venv движка
LUFS, TRUE_PEAK = -14.0, -1.0  # правило сдачи (deliver.py)


def najti_src(video, src):
    if src:
        return pathlib.Path(src)
    v = pathlib.Path(video).resolve()
    for c in (v.parent / "движок" / "src", v.parent.parent / "движок" / "src", pathlib.Path.cwd() / "src", v.parent / "src"):
        if (c / "recept.json").exists():
            return c
    return None


def harakter(wav):
    """Замер звука: яркость (Гц), тональность (0–1), сколько звенит (с). Колокольчик = ярко + тонально + звенит."""
    try:
        import numpy as np
    except ImportError:  # старая установка без numpy — звук не проверяем, но сдачу не ломаем (python3 install.py доставит)
        return 0, 0, 0
    sr = 22050
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                                     capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    win, hop = 2048, 512
    if len(x) < win * 2:
        return 0, 0, 0
    n = (len(x) - win) // hop
    fr = np.lib.stride_tricks.as_strided(x, (n, win), (x.strides[0] * hop, x.strides[0])) * np.hanning(win)
    S = np.abs(np.fft.rfft(fr, axis=1)); f = np.fft.rfftfreq(win, 1 / sr)
    e = (S ** 2).sum(1); w = e / (e.sum() + 1e-12)
    cen = float(((S * f).sum(1) / (S.sum(1) + 1e-9) * w).sum())
    flat = float((np.exp(np.log(S + 1e-9).mean(1)) / (S.mean(1) + 1e-9) * w).sum())
    env = 10 * np.log10(e + 1e-12)
    ring = float((env > env.max() - 20).sum() * hop / sr)
    return cen, 1 - flat, ring


def gromkost(video):
    """(интегральная громкость LUFS, true peak dBFS) — один проход ebur128 с peak=true."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    return (float(m[-1]) if m else None), (float(pk[-1]) if pk else None)


def fps_of(path):
    """частота кадров видеопотока (r_frame_rate), 0 — не удалось"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        a, _, b = r.stdout.strip().partition("/")
        return float(a) / float(b or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def dlitelnost(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def zamerzaniya(video, src):
    """Застывания лица: freezedetect по центру кадра (лицо) в окне каждого куска litso.json [start; end + 0,5]."""
    lj = src / "litso.json" if src else None
    if not lj or not lj.exists():
        return []
    try:
        kuski = json.loads(lj.read_text(encoding="utf-8"))
    except Exception:
        return []
    konec = dlitelnost(str(video))

    def stopy(crop):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf",
                            f"crop={crop},scale=320:-2,freezedetect=n=-58dB:d=0.12", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
        s = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r)]
        e = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r)]
        return list(zip(s, e + [konec] * (len(s) - len(e))))

    # застывший кадр аватара стоит целиком: лицо по центру И тело ниже. Стоп только в центре — это Б-ролл сплита
    # (окно сверху, лицо сдвинуто вниз; тёмный или медленный Б-ролл под затемнением, ролик 80 28.11) — не лицо
    niz = stopy("iw*0.30:ih*0.16:iw*0.35:ih*0.66")
    st, en = [], []
    for a, b in stopy("iw*0.30:ih*0.22:iw*0.35:ih*0.18"):
        for c, d in niz:
            if min(b, d) - max(a, c) >= 0.1:
                st.append(max(a, c)); en.append(min(b, d))
    out = []
    for a, b in zip(st, en + [konec] * (len(st) - len(en))):
        if b <= 0.2:  # первые кадры — обложка, её вшивает deliver.py (ложная ошибка у любого ролика, 74 27.11)
            continue
        for k in kuski:
            zhiv = k["start"] + k.get("live", k["end"] - k["start"])
            # застывшее лицо начинается, пока лицо на экране (держат последний кадр — с конца живого куска);
            # стоп, начавшийся позже, или касание окна на 1–2 кадра — статичная карточка/плашка соседнего плана (ролик 76 27.11)
            if a < min(k["end"], zhiv) + 0.15 and min(b, k["end"] + 0.5) - max(a, k["start"]) >= 0.12:
                out.append(f"лицо {k['id']} застыло {a:.2f}–{b:.2f} с ({b - a:.2f} с; кусок {k['start']:.2f}–{k['end']:.2f}, "
                           f"живой до {k['start'] + k.get('live', k['end'] - k['start']):.2f}) — уходить из лица по kit/litso vyhod(), клип не дотягивать (kuski.py)")
                break
    return out


def chernye(video):
    """Чёрные кадры (дыры между планами): blackdetect от 1 кадра. Первые 0,2 с (обложка) и последние 1,5 с (затемнение концовки) не смотрим."""
    konec = dlitelnost(str(video))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf", "scale=270:-2,blackdetect=d=0.03:pix_th=0.08:pic_th=0.97",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    out = []
    for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r):
        a, b = float(a), float(b)
        if a < 0.2 or a > konec - 1.5:
            continue
        out.append(f"чёрные кадры {a:.2f}–{b:.2f} с ({round((b - a) * 30)} кадр.) — дыра между планами: план начинать там, где кончился прошлый "
                   f"(a = прошлый b), границы округлять до целых кадров")
    return out


# Ядро трендового монтажа — разбор 22 эталонов Бобби 25.10, детали kit/trend.tsx, описание — приёмы.md «Тренд».
# Ролики 60–74 ставили почти только Flash (Бобби 27.11: «разбирали, а самое важное ты не применяешь»).
YADRO = {"BigSmall": "мелкое + огромное (смешанные шрифты, ключевое жирным)", "BlurWords": "слово из размытия",
         "PullIn": "отъезд-склейка", "BehindText": "текст за спикером", "PopForward": "пример-вырезка вылетает вперёд",
         "Flash": "вспышка-переход со свушем", "PushCut": "толчок в склейку (свод 27.11)"}
YADRO_MIN = 3
DEMO = {"Zhivoe.tsx", "TrendDemo.tsx", "Varianty.tsx", "NovoeDemo.tsx", "KartaDemo.tsx", "Root.tsx", "Cover.tsx", "Povtor.tsx"}


def zhivoe(src):
    """сцену ролика ведёт шаблонный Zhivoe.tsx (живая запись, rezka.py)"""
    r = pathlib.Path(src) / "Reel.tsx"
    return r.exists() and '"./Zhivoe"' in r.read_text(encoding="utf-8", errors="ignore")


def tryuki(src):
    """сколько приёмов ядра реально стоит в сценах ролика; Title с рецептом tekst=blur считается словом из размытия"""
    if not src or zhivoe(src):  # ролик из живой записи собирается строго по plan.json: приёмы ядра считает plan.py
        return []
    txt = " ".join(f.read_text(encoding="utf-8", errors="ignore") for f in src.glob("*.tsx") if f.name not in DEMO)
    est = {n for n in YADRO if re.search(r"<" + n + r"\b", txt)}
    try:
        if json.loads((src / "recept.json").read_text(encoding="utf-8"))["pick"].get("tekst") in ("blur", "rise", "fast") and "<Title" in txt:
            est.add("BlurWords")
        if any(x in ("dive", "pull") for x in json.loads((src / "recept.json").read_text(encoding="utf-8"))["pick"].get("perehody", [])):
            est.add("PullIn")
        if "push" in json.loads((src / "recept.json").read_text(encoding="utf-8"))["pick"].get("perehody", []) and "<Shots" in txt:
            est.add("PushCut")
    except Exception:
        pass
    if len(est) >= YADRO_MIN:
        return []
    net = [f"{n} — {YADRO[n]}" for n in YADRO if n not in est]
    return [f"трендовых приёмов ядра {len(est)} из {YADRO_MIN} нужных (стоят: {', '.join(sorted(est)) or 'ничего'}). "
            f"Добавить из kit/trend.tsx: " + "; ".join(net)]


def stil_donora(src):
    """True — в движке ролика лежит src/stil.json со стилем Kels AI (пишет запуск ролика)"""
    try:
        return json.loads((src / "stil.json").read_text(encoding="utf-8"))["stil"] == "kels-ai"
    except Exception:
        return False


# ---------- свежесть кода: правка в src не попала в видео (ролик 107, 06.12.2026) ----------
SVEZHEST_PROPUSK = {"plan.json", "cover.json", "Cover.tsx"}  # обложка и план в body.mp4 не рендерятся


def svezhest_koda(video, src=None, telo=None):
    """→ [ошибка] если любой файл в src новее тела ролика (body.mp4 рядом с видео; нет — само видео; --telo — явно). Тело собирает Remotion
    из src: правка позже рендера в видео не попала. Без src или без тела проверять нечем — []. Допуск 1 с (точность файловой системы)."""
    src = najti_src(video, src)
    v = pathlib.Path(video).resolve()
    if not src or not src.is_dir():
        return []
    ref = pathlib.Path(telo).resolve() if telo else v.parent / "body.mp4"
    if not ref.exists():
        ref = v
    if not ref.exists():
        return []
    t0 = ref.stat().st_mtime
    nov = []
    for f in src.rglob("*"):
        if not f.is_file() or any(x.startswith(".") or x in ("node_modules", "__pycache__") for x in f.relative_to(src).parts):
            continue
        rel = f.relative_to(src)
        if f.name in SVEZHEST_PROPUSK or rel.parts[0] == "cover" or f.suffix in (".md", ".txt", ".log", ".pyc"):
            continue
        if f.stat().st_mtime > t0 + 1.0:
            nov.append((f.stat().st_mtime, rel))
    if not nov:
        return []
    nov.sort(reverse=True)
    hm = lambda t: time.strftime("%d.%m %H:%M:%S", time.localtime(t))
    dt = nov[0][0] - t0
    razn = f"{dt / 60:.0f} мин" if dt >= 90 else f"{dt:.0f} с"
    return [f"код новее рендера — перерендерь: {nov[0][1]} изменён {hm(nov[0][0])}, а {ref.name} собран {hm(t0)} (на {razn} раньше)"
            + (f"; ещё {len(nov) - 1} файл(ов) новее: " + ", ".join(str(r) for _, r in nov[1:4]) + (" …" if len(nov) > 4 else "") if len(nov) > 1 else "")
            + ". Этих правок в видео нет — пересобери тело (сборка.sh / npx remotion render) и сдавай заново"]


# ---------- плашка гасит субтитры, а голос под ней говорит то, чего в плашке нет (ролик 107, 06.12.2026) ----------
BIG_ITEM = re.compile(r'\{[^{}]*?\bat:\s*([\d.]+)\s*,\s*to:\s*([\d.]+)\s*,[^{}]*?\bmain:\s*"([^"]*)"(?:[^{}]*?\bsmall:\s*"([^"]*)")?[^{}]*?\}')
# числительные (кыргызча и по-русски): плашка с цифрой читает их за голос — «үч жүз метр» = «300 М»
CHISLA = {"бир", "эки", "үч", "төрт", "беш", "алты", "жети", "сегиз", "тогуз", "он", "жыйырма", "отуз", "кырк", "элүү", "алтымыш", "жетимиш", "сексен",
          "токсон", "жүз", "миң", "жарым", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять", "десять", "двадцать",
          "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто", "сто", "двести", "триста", "тысяча", "тысяч"}
CHISLA_KORNI = ("миллион", "миллиард", "триллион", "пайыз", "процент", "тысяч")
SIMVOLY = {"$": ("доллар", "долл"), "%": ("пайыз", "процент"), "€": ("евро",), "₸": ("теңге", "тенге"), "°": ("градус", "градус")}


def _slova(s):
    return [w for w in re.findall(r"[\w$%€₸°]+", s.lower().replace("ё", "е")) if w]


def _v_plashke(w, tokeny, cifra):
    """слово голоса w есть в плашке: то же слово/основа (общий корень ≥4), число при цифре в плашке, аббревиатура (м, см, млрд), символ ($, %)"""
    if cifra and (w.isdigit() or w in CHISLA or w.startswith(CHISLA_KORNI)):
        return True
    for t in tokeny:
        if w == t or (len(w) >= 4 and len(t) >= 4 and (w.startswith(t[:4]) and t.startswith(w[:4]))):
            return True
        if t in SIMVOLY and w.startswith(SIMVOLY[t]):
            return True
        if t.isalpha() and len(t) <= 4 and t[0] == w[0] and re.search(".*".join(re.escape(c) for c in t), w):  # аббревиатура: буквы по порядку
            return True
    return False


def plashki_gasyat_subtitry(src):
    """→ [замечания]. В сценах ролика: массив BIG (крупные слова {at, to, main, small}) + bigActive (гасит субтитры на время плашки). Если под
    плашкой (words.json в src) голос говорит слова ≥3 букв, которых в плашке нет, — без звука их не прочесть: сузить bigActive (в 107:
    `t >= 2.36 && BIG.some(…)` — хук не гаснет) или вписать слова в small. Одно лишнее слово — не шум, предупреждаем с двух."""
    if not src or not (src / "words.json").exists():
        return []
    try:
        ws = json.loads((src / "words.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    M = lambda t: t
    if (src / "words-klon.json").exists():  # переозвучка (ролик 101): времена плашек записаны по старому голосу, kit переводит их M(t)
        try:
            old = [w["start"] for w in json.loads((src / "words-klon.json").read_text(encoding="utf-8"))]
            new = [w["start"] for w in ws]

            def M(t):
                if t <= old[0]:
                    return t
                for i in range(1, len(old)):
                    if t <= old[i]:
                        return new[i - 1] + (t - old[i - 1]) * (new[i] - new[i - 1]) / max(1e-3, old[i] - old[i - 1])
                return new[-1] + (t - old[-1])
        except Exception:
            pass
    out = []
    for f in sorted(src.glob("*.tsx")):
        if f.name in DEMO or f.name in ("Klipy.tsx", "Reel.tsx", "ui.tsx", "sound.tsx", "Poverh.tsx"):
            continue
        txt = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"const bigActive\s*=\s*\(t[^)]*\)\s*=>\s*([^;\n]+)", txt)
        if not m:  # субтитры плашкой не гасятся — нечего проверять
            continue
        g = re.search(r"t\s*>=\s*([\d.]+)\s*&&", m.group(1))
        gate = float(g.group(1)) if g else 0.0
        remap = M if "M(b.at)" in txt else (lambda t: t)
        for a, b, main, small in BIG_ITEM.findall(txt):
            lo, hi = max(remap(float(a)) - 0.05, gate), remap(float(b))
            if hi <= lo:
                continue
            plate = (main + " " + (small or "")).lower().replace("ё", "е")
            tokeny = _slova(plate)
            cifra = bool(re.search(r"\d", plate))
            net = [re.sub(r"[^\w]", "", w["text"].lower()) for w in ws if lo <= (w["start"] + w["end"]) / 2 <= hi]
            net = [w for w in net if len(w) >= 3 and not _v_plashke(w, tokeny, cifra)]
            if len(net) >= 2:
                out.append(f"плашка «{main}{' / ' + small if small else ''}» ({lo:.2f}–{hi:.2f} с, {f.name}) гасит субтитры, а голос говорит «{' '.join(net)}» — "
                           f"в плашке этого нет, без звука не прочесть. Сузить bigActive для этой плашки (хук не гасить: `t >= 2.36 && …`) или вписать слова в small")
    if len(out) > 3:  # у каждого 3D-ролика плашки гасят речь — не засорять сдачу: первые три (хук важнее), остальное счётчиком
        out = out[:3] + [f"…и ещё {len(out) - 3} плашек гасят субтитры так же (python3 -I proverka.py ВИДЕО --src … покажет те же замечания)"]
    return out


def proverit(video, src=None):
    src = najti_src(video, src)
    errs, warns = [], []
    dur = dlitelnost(video)

    if src:
        pub = src.parent / "public"
        kod = " ".join(f.read_text(encoding="utf-8", errors="ignore") for f in src.rglob("*.ts*"))
        for wav in sorted(list(pub.glob("sfx/*.wav")) + list(pub.glob("pak/**/*.wav"))):
            if f'"{wav.stem}"' not in kod and wav.name not in kod and "pak" not in wav.parts:
                continue  # лежит, но в ролике не звучит
            cen, ton, ring = harakter(wav)
            if cen > 2000 and ton > 0.85 and ring > 0.5:
                errs.append(f"дешёвый звук {wav.relative_to(pub)}: звенит {ring:.2f} с, яркость {cen:.0f} Гц (колокольчик/шиммер) — "
                            f"заменить на удар, бас, щелчок или фоли (pak.py find удар)")

    lufs, peak = gromkost(video)
    if lufs is not None and abs(lufs - LUFS) > 1.0:
        warns.append(f"громкость {lufs:.1f} LUFS, норма {LUFS:.0f} ±1 (deliver.py выровняет)")
    if peak is not None and peak > TRUE_PEAK:
        warns.append(f"true peak {peak:.1f} dBFS выше {TRUE_PEAK:.0f} — на телефоне будет клип (deliver.py выровняет)")
    # частота кусков видео ≠ частоте ролика (HeyGen отдаёт 25 к/с, ролик 30) — каждый 6-й кадр повторяется, лицо дёргается
    # (ролик 68, 24.11.2026). Чинить: ffmpeg -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    if src and (src.parent / "public" / "clips").is_dir():
        fps_v = fps_of(video)
        for clip in sorted((src.parent / "public" / "clips").glob("*.mp4")):
            f = fps_of(clip)
            if fps_v and f and abs(f - fps_v) > 0.5:
                errs.append(f"клип {clip.name}: {f:g} к/с, а ролик {fps_v:g} — кадры повторяются, движение дёргается. Перегнать: "
                            f'ffmpeg -i {clip.name} -vf "minterpolate=fps={fps_v:g}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" …')
    errs += zamerzaniya(video, src)
    errs += chernye(video)
    donor = stil_donora(src)  # стиль Kels AI повторяет донора: приёмы ядра и план других стилей ему не нужны (Бобби 29.11)
    if not donor:
        errs += tryuki(src)
    if src and not donor:  # план монтажа до сцен — обязателен (plan.py, Бобби 27.11): нет или с ошибками — ролик не сдаётся
        import plan
        pe, pw = plan.proverit(src)
        errs += ["план: " + e for e in pe]
        warns += ["план: " + w for w in pw]
    # то, что kritik ловил глазами в каждом ролике (аудит 24.11): безопасные зоны, стоп-кадр у концовки, дубли, чужой текст, мыло
    import tekst
    e2, w2 = tekst.proverit_tekst(video, src, dur)
    errs += e2
    warns += w2
    if src and not donor:
        warns += plashki_gasyat_subtitry(src)
    if src:  # начало без приветствия и разгона (hook.py, 09.12.2026)
        import hook
        e3, w3 = hook.proverit_hook(src)
        errs += e3
        warns += w3
    return errs, warns, dur


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    opt = lambda n: a[a.index(n) + 1] if n in a else None
    errs, warns, dur = proverit(a[0], opt("--src"))
    errs += svezhest_koda(a[0], opt("--src"), opt("--telo"))
    print(f"ролик {dur:.1f} с")
    for e in errs:
        print("ОШИБКА  " + e)
    for w in warns:
        print("замечание  " + w)
    print("итог: " + ("есть ошибки — до показа исправить" if errs else "ошибок нет"))
    import status
    status.otmetit(najti_src(a[0], opt("--src")), "проверка с ошибками" if errs else "проверка без ошибок",
                   f"{pathlib.Path(a[0]).name}, ошибок {len(errs)}, замечаний {len(warns)}")
    sys.exit(1 if errs else 0)
