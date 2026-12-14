"""Живая запись → короткая речь без пауз и дублей, слова и картинка под неё. Режет только по тишине, речь не меняет. Mac и Windows.
Весь путь «запись → рилс» по шагам — живая-запись.md.

  python3 -I инструменты/rezka.py slova ЗАПИСЬ -o words.json [--tekst сценарий.txt]       слова со временем: «слух» на этом компьютере, кыргызский и русский
                                                        [--chem whisper --lang en]        другие языки — faster-whisper
  python3 -I инструменты/rezka.py tekst words.json                                        текст фразами с временем + слова на перепроверку
  python3 -I инструменты/rezka.py dubli words.json                                        таблица дублей: какая фраза сказана несколько раз и где
  python3 -I инструменты/rezka.py rez ЗАПИСЬ words.json --dvizhok ПАПКА_ДВИЖКА (--frazy фразы.txt | --ubrat "12.3-15.1,20-21.4")
         [--proverka]              ничего не писать, только показать, где пройдут разрезы
         [--kadr 596:1060:6:10]    окно записи Ш:В:X:Y (чужие титры и пустые поля — за кадр); без ключа — середина 9:16
         [--fokus "50% 30%"]       куда сдвинуть середину, если человек не по центру
         [--golos]                 только голос: на экране слайды или стоки, картинку собираем заново
         [--pauza 0.16]            до скольких секунд ужимать паузы длиннее 0,28 с внутри фразы (0 — не трогать)
         [--fps 25]                частота ролика; без ключа — из записи
         [--ton sredne]            тон плана: dinamichno | sredne | spokoyno; без ключа — из рецепта ролика (recept.py)
         [--format horizontal]     урок, запись экрана: монтаж для композиции Klipy (src/montazh.json), картинка и звук — из самой записи

ФРАЗЫ.txt  что оставить, в порядке ролика. Одна строка — один цельный кусок записи. Писать сразу чисто: заглавные, запятые, «ата-энелер»
           через дефис. « | » делит кусок на строки субтитров (2–4 слова). Фразу сказали несколько раз — впереди секунда записи:
           «13.4> Мунун ичи бүт кант». Стык на слух плохой — границы руками в конце строки: « @ 0.20-3.65» или одна: « @ -3.65». # — заметка.
--ubrat    быстрый путь без файла фраз: оставить всё, кроме этих секунд (дубли, оговорки). Паузы длиннее 0,35 с вырезаются сами.

Вертикаль пишет в движок для композиции Reel: public/voice.wav, public/clips/zapis.mp4, src/words.json, src/styki.json, src/chastota.json и
заготовку плана src/plan.json (режешь заново — решения у неизменённых фраз остаются);
в исходники/ ролика (нет её — в нарезка/) — куски.json (какая секунда записи где стоит) и голос.wav: послушать стыки.
"""
import argparse, difflib, json, math, os, pathlib, re, shutil, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _env

# голос из живой комнаты: срезать гул, подтянуть тихое, −16 LUFS (как ждёт sound.tsx)
GOLOS = ("highpass=f=75,acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120:makeup=2,"
         "loudnorm=I=-16:TP=-2:LRA=9:linear=true,apad=pad_dur=1")
HVOST = 1.4  # с картинки после последнего слова: под хвост ролика


def slova(a):
    if a.chem == "sluh":
        import sluh
        if not sluh.est():
            sys.exit("✗ " + sluh.kak_postavit())
        return sluh.slova(argparse.Namespace(zapis=a.video, o=a.o, tekst=a.tekst))
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit(f"нет faster-whisper: \"{_env.VENV_BIN / 'python'}\" -m pip install faster-whisper (модель small ~500 МБ скачается один раз) "
                 "и запусти rezka.py этим же Python")
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(a.video, language=a.lang, vad_filter=True, word_timestamps=True)
    out = [{"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "p": round(w.probability, 2)} for s in segs for w in s.words]
    pathlib.Path(a.o).write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(out)} слов, {out[-1]['end'] if out else 0:.1f} с → {a.o}")


def _frazy(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        pauza = nxt["start"] - w["end"] if nxt else 9
        # «слух» пишет без знаков: длинную речь без больших пауз рвём на меньшей
        if pauza > 0.4 or w["text"][-1:] in ".!?…" or (w["end"] - cur[0]["start"] > 8 and pauza >= 0.12):
            out.append(cur)
            cur = []
    return out


def tekst(a):
    words = json.loads(pathlib.Path(a.words).read_text(encoding="utf-8"))
    somn = []
    for cur in _frazy(words):
        print(f"{cur[0]['start']:7.2f}–{cur[-1]['end']:7.2f}  {' '.join(x['text'] for x in cur)}")
        for i, w in enumerate(cur):
            s = w["text"].strip(".,!?…«»\"()")
            pochemu = ("цифра" if re.search(r"\d", s) else "латиница" if re.search(r"[A-Za-z]{2,}", s) else
                       "неуверенно" if w.get("p", 1) < 0.5 else "имя?" if i and s[:1].isupper() and len(s) > 2 else "")
            if pochemu:
                somn.append(f"{w['start']:7.2f}  {w['text']}  ({pochemu})")
    if somn:
        # распознавание ошибается в именах, названиях и числах: в субтитрах это видно сразу — показать автору до сборки
        print("\nПроверь на слух и покажи автору (имена, названия, цифры, неуверенно распознанное):")
        print("\n".join(somn))


def _norm(cur):
    return [re.sub(r"[^\w-]", "", x["text"].lower()) for x in cur if re.sub(r"[^\w-]", "", x["text"])]


def dubli(a):
    """Повторные попытки одной фразы. Последний дубль не лучший автоматически: выбирает человек или модель по смыслу и подаче."""
    fr = [c for c in _frazy(json.loads(pathlib.Path(a.words).read_text(encoding="utf-8"))) if _norm(c)]
    gruppa = list(range(len(fr)))
    for i in range(len(fr)):
        for j in range(i + 1, min(i + 7, len(fr))):
            x, y = _norm(fr[i]), _norm(fr[j])
            n = min(len(x), len(y), 4)
            pohozhe = difflib.SequenceMatcher(None, " ".join(x), " ".join(y)).ratio()
            if (n >= 3 and x[:n] == y[:n]) or (min(len(x), len(y)) >= 3 and pohozhe >= 0.7):
                gruppa[j] = gruppa[i]
    naideno = 0
    for g in sorted(set(gruppa)):
        ids = [i for i in range(len(fr)) if gruppa[i] == g]
        if len(ids) < 2:
            continue
        naideno += 1
        print(f"\nФраза {naideno}: {len(ids)} дубля")
        for k, i in enumerate(ids, 1):
            c = fr[i]
            ps = [w["p"] for w in c if "p" in w]
            uv = f"  уверенность {sum(ps) / len(ps):.2f}" if ps else ""
            print(f"  дубль {k}  {c[0]['start']:7.2f}–{c[-1]['end']:7.2f}  {c[-1]['end'] - c[0]['start']:4.1f} с{uv}  {' '.join(x['text'] for x in c)}")
        print("  оставить один, остальные — в --ubrat (секунды из таблицы). Последний не лучший автоматически: сравни смысл, полноту фразы и подачу;")
        print("  если дубли говорят разное и по записи неясно, что хотел автор, — спроси его, показав эту таблицу.")
    print(f"\nдублей: {naideno}" if naideno else "дублей не найдено: оговорки ищи в rezka.py tekst")


def spans(s):
    return [tuple(float(x) for x in p.split("-")) for p in s.split(",")] if s else []


def zapis_svoistva(f):
    """{video, shir, vys, fps, hdr, matrica} — размеры уже после поворота (телефон пишет лёжа и ставит метку)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate,color_transfer,color_space:stream_side_data=rotation:stream_disposition=attached_pic",
                        "-of", "json", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    st = (json.loads(r.stdout or "{}").get("streams") or [None])[0]
    if not st or (st.get("disposition") or {}).get("attached_pic"):  # звук; обложка в m4a — не видео
        return {"video": False}

    def drob(x):
        a, _, b = str(x or "0").partition("/")
        return float(a) / float(b or 1) if float(b or 1) else 0.0
    w, h = int(st["width"]), int(st["height"])
    pov = next((abs(int(float(d["rotation"]))) for d in st.get("side_data_list", []) if "rotation" in d), 0)
    if pov % 180 == 90:
        w, h = h, w
    return {"video": True, "shir": w, "vys": h, "fps": drob(st.get("avg_frame_rate")) or drob(st.get("r_frame_rate")),
            "hdr": st.get("color_transfer") in ("arib-std-b67", "smpte2084"), "matrica": st.get("color_space", "unknown")}


def chastota(fps):
    """Частота ролика из записи: 25 → 25, 29,97 → 30, 50 → 25, 60 → 30, 24 → 24. Лишние кадры не выдумываем и ровный шаг не рвём."""
    while fps > 33:
        fps /= 2
    return min((24, 25, 30), key=lambda x: abs(x - fps)) if fps > 1 else 30


def zapisat_chastotu(dv, fps):
    c, lib = dv / "src" / "chastota.json", dv / "src" / "lib.ts"
    if "chastota.json" in lib.read_text(encoding="utf-8"):
        c.write_text(json.dumps({"fps": fps}) + "\n", encoding="utf-8")
    else:  # движок, собранный из старого шаблона
        t = lib.read_text(encoding="utf-8")
        lib.write_text(re.sub(r"export const FPS = \d+;", f"export const FPS = {fps};", t), encoding="utf-8")


def gruppy(words, drop, pauza=0.35):
    """--ubrat: подряд идущие оставленные слова; рвём там, где что-то выброшено или пауза длинная. → [(первое, последнее слово)]"""
    out = []
    for i, w in enumerate(words):
        if any(lo <= (w["start"] + w["end"]) / 2 <= hi for lo, hi in drop):
            continue
        if out and out[-1][1] == i - 1 and w["start"] - words[i - 1]["end"] <= pauza:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


def zayavki(a, slova):
    """Что оставить → [{n, i, j, gr, vid, konec_stroki, ruka, zam}] по файлу фраз или по --ubrat."""
    from tishina import chisto, naiti
    if not a.frazy:
        g = gruppy(slova, spans(a.ubrat))
        if not g:
            sys.exit("✗ после --ubrat не осталось слов")
        return [dict(n=n, i=i, j=j, gr=[(k, k) for k in range(i, j + 1)], vid=[w["text"] for w in slova[i:j + 1]], konec_stroki=set(), ruka=("", ""), zam="")
                for n, (i, j) in enumerate(g, 1)]
    out, s = [], 0
    for n, st in enumerate(pathlib.Path(a.frazy).read_text(encoding="utf-8-sig").splitlines(), 1):
        st = st.strip()
        if not st or st.startswith("#"):
            continue
        r = re.search(r"\s@\s*([\d.]*)\s*-\s*([\d.]*)$", st)
        st, ruka = (st[:r.start()], (r[1], r[2])) if r else (st, ("", ""))
        m = re.match(r"([\d.]+)\s*>\s*(.+)", st)
        sek, st = (float(m[1]), m[2]) if m else (None, st)
        vid, konec_stroki = [], set()
        for stroka in (z.split() for z in st.split("|")):
            # тире и кавычки отдельно от слов — не слова: цепляем к соседнему
            for w in stroka:
                if chisto(w) or not vid:
                    vid.append(w)
                else:
                    vid[-1] += " " + w
            if vid:
                konec_stroki.add(len(vid) - 1)
        gr, zam = naiti(slova, [chisto(w) for w in vid], s, sek)
        if not gr:
            sys.exit(f"✗ строка {n}: «{st[:60]}» в записи не нашёл. Сверь слова с rezka.py tekst; того, чего в записи не говорили, добавить нельзя")
        out.append(dict(n=n, i=gr[0][0], j=gr[-1][1], gr=gr, vid=vid, konec_stroki=konec_stroki, ruka=ruka, zam=zam))
        s = out[-1]["j"] + 1
    if not out:
        sys.exit("✗ в файле фраз нет строк")
    return out


def okno(a, sv):
    """Фильтр: какое окно записи показываем и до какого размера тянем."""
    if a.kadr:
        w, h, *_ = (int(x) for x in a.kadr.split(":"))
        crop = f"crop={a.kadr}"
    else:
        w, h = min(sv["shir"], sv["vys"] * 9 // 16), min(sv["vys"], sv["shir"] * 16 // 9)
        fx, fy = ([float(x.strip(" %")) / 100 for x in a.fokus.split()] + [0.5, 0.5])[:2] if a.fokus else (0.5, 0.5)
        crop = f"crop={w}:{h}:(iw-ow)*{fx:g}:(ih-oh)*{fy:g}"
    # запас под крупный план: из 4K берём 1440, мелкое окно чуть чистим и точим
    W, H = (1440, 2560) if w >= 1400 else (1080, 1920)
    matrica = "" if sv["matrica"] in ("bt709", "bt2020nc", "smpte170m", "bt470bg") else (":in_color_matrix=bt709" if sv["vys"] >= 720 else ":in_color_matrix=bt601")
    f = [crop] + (["hqdn3d=1.2:1.2:3:3"] if w < 1000 else [])
    if sv["hdr"]:  # iPhone по умолчанию снимает в HDR: без перевода лицо серое
        est = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        if " zscale " in est:
            f += ["zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"]
            matrica = ":in_color_matrix=bt709"
        else:
            print("! запись в HDR, а этот ffmpeg перевести её не умеет: цвета будут бледнее. На iPhone: Настройки → Камера → Запись видео → HDR-видео выключить")
    f += [f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos{matrica}:out_color_matrix=bt709:out_range=tv", f"crop={W}:{H}"]
    return ",".join(f + (["unsharp=5:5:0.7:3:3:0.0"] if w < 1000 else []) + ["setsar=1"])


def rez(a):
    _env.v_okruzhenii("numpy")
    import numpy as np
    from tishina import SR, Tishina, zvuk
    dv, vert = pathlib.Path(a.dvizhok), a.format == "vertical"
    if not (dv / "src" / "lib.ts").exists():
        sys.exit(f"✗ {dv}: это не папка движка ролика (нет src/lib.ts)")
    if not pathlib.Path(a.video).is_file():
        sys.exit(f"✗ нет файла: {a.video}")
    slova = json.loads(pathlib.Path(a.words).read_text(encoding="utf-8"))
    sv = zapis_svoistva(a.video)
    golos = a.golos or not sv["video"]
    fps = a.fps or (chastota(sv["fps"]) if sv["video"] else 30)
    spisok = zayavki(a, slova)
    x = zvuk(a.video)
    T, dl = Tishina(x), len(x) / SR
    kuski, novye, pos, pred, plohih = [], [], 0, -1.0, 0
    for z in spisok:
        i, j = z["i"], z["j"]
        do, po = slova[i - 1] if i else None, slova[j + 1] if j + 1 < len(slova) else None
        A, ok1 = T.nachalo(slova[i]["start"], max((do["start"] + do["end"]) / 2 if do else 0, 0))
        B, ok2 = T.konec(slova[j]["end"], min((po["start"] + po["end"]) / 2, po["start"] + 0.12) if po else dl, po["start"] if po else dl)
        if z["ruka"][0]: A, ok1 = float(z["ruka"][0]), True
        if z["ruka"][1]: B, ok2 = float(z["ruka"][1]), True
        if A < pred <= A + 0.3: A = pred  # соседний кусок: один и тот же звук дважды не берём
        pred = B
        # длинные паузы внутри фразы ужимаем: половина тишины с каждой стороны
        chasti, t0 = [], A
        for u, v in T.pauzy:
            if a.pauza and u > A + 0.1 and v < B - 0.1 and v - u >= max(0.28, a.pauza + 0.05):
                chasti.append((t0, u + a.pauza * 0.55)); t0 = v - a.pauza * 0.45
        chasti.append((t0, B))
        print(f"{z['n']:3} {A:7.2f}–{B:6.2f}  в ролике {pos / fps:6.2f}  {' '.join(z['vid'])[:64]}" + (f"  (пауз ужато {len(chasti) - 1})" if len(chasti) > 1 else ""))
        for ok, g, t in ((ok1, "начало", A), (ok2, "конец", B)):
            if not ok:
                plohih += 1
                print(f"      ! {g} {t:.2f}: паузы нет, слова слиты — переслушай стык или возьми соседнее слово")
        if z["zam"]:
            print(f"      ! {z['zam']}: в записи «{' '.join(w['text'] for w in slova[i:j + 1])[:70]}»")
        moi = []
        for c, d in chasti:
            f0, f1 = math.floor(c * fps + 1e-6), math.ceil(d * fps - 1e-6)
            moi.append(dict(n=z["n"], a=round(c, 3), b=round(d, 3), f0=f0, f1=f1, pos=pos)); pos += f1 - f0

        def v_rolik(t):
            k = min(moi, key=lambda q: 0 if q["a"] <= t <= q["b"] else min(abs(t - q["a"]), abs(t - q["b"])))
            return k["pos"] / fps + min(max(t, k["a"]), k["b"]) - k["f0"] / fps
        for nw, (w, (g, h)) in enumerate(zip(z["vid"], z["gr"])):
            t1, t2 = v_rolik(slova[g]["start"]), v_rolik(slova[h]["end"])
            if novye and t1 <= novye[-1]["start"]: t1 = novye[-1]["end"]
            novye.append(dict(text=w, start=round(t1, 3), end=round(max(t2, t1 + 0.08), 3), **({"stroka": True} if nw in z["konec_stroki"] else {})))
        kuski += moi
    for w, d in zip(novye, novye[1:]):
        if d["start"] - w["end"] >= 0.15:
            w["pause_after"] = round(d["start"] - w["end"], 3)
    bylo = slova[-1]["end"] - slova[0]["start"]
    print(f"кусков {len(kuski)}, слов {len(novye)} из {len(slova)}, было {bylo:.1f} с речи, стало {pos / fps:.1f} с, {fps} кадров в секунду"
          + (f"; сомнительных стыков {plohih}" if plohih else ""))
    if a.proverka:
        return

    papka = dv.resolve().parent / "исходники"  # папка ролика завода; без завода — своя
    papka = papka if papka.is_dir() else papka.with_name("нарезка")
    papka.mkdir(exist_ok=True)
    zapisat_chastotu(dv, fps)

    def pisat(f, d):
        f.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
    pisat(papka / "куски.json", kuski)
    pisat(dv / "src" / "words.json", novye)
    if not vert:  # урок, запись экрана: картинка и звук берутся из самой записи, Klipy режет её при сборке
        if golos and not sv["video"]:
            sys.exit("✗ --format horizontal нужен файл с картинкой")
        dst = dv / "public" / "klipy" / ("zapis" + pathlib.Path(a.video).suffix.lower())
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            dst.unlink()
        try:
            os.link(a.video, dst)  # тяжёлую запись не дублируем
        except OSError:
            shutil.copy(a.video, dst)
        f = dv / "src" / "montazh.json"
        m = json.loads(f.read_text(encoding="utf-8"))
        m["format"] = a.format
        klip = {"src": f"klipy/{dst.name}", "zvuk": True, "kamera": "none", **({"fokus": a.fokus} if a.fokus else {})}
        m["klipy"] = [{**klip, "ot": round(k["f0"] / fps, 4), "do": round(k["f1"] / fps, 4)} for k in kuski]
        f.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"готово: {f}. Рендер: COMP=Klipy node render.mjs")
        return

    (dv / "public" / "clips").mkdir(parents=True, exist_ok=True)
    pisat(dv / "src" / "styki.json", [round(k["pos"] / fps, 3) for k in kuski[1:]])
    y = np.zeros(pos * SR // fps, np.float32)
    for k in kuski:  # мягкие края у каждого куска: на стыке нет щелчка
        c = x[int(k["a"] * SR):int(k["b"] * SR)].copy()
        u, v = int(.008 * SR), int(.014 * SR)
        c[:u] *= np.linspace(0, 1, u); c[-v:] *= np.linspace(1, 0, v)
        o = k["pos"] * SR // fps + int(k["a"] * SR) - k["f0"] * SR // fps
        y[o:o + len(c)] = c[:len(y) - o]
    ff = ["ffmpeg", "-v", "error", "-y"]
    subprocess.run([*ff, "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", str(papka / "голос.wav")],
                   input=(np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes(), check=True)
    subprocess.run([*ff, "-i", str(papka / "голос.wav"), "-af", GOLOS, "-ar", str(SR), str(dv / "public" / "voice.wav")], check=True)
    if not golos:
        # хвост под конец ролика — живой: запись идёт дальше, пока человек молчит; не хватило — последний кадр
        po = slova[spisok[-1]["j"] + 1]["start"] - 0.1 if spisok[-1]["j"] + 1 < len(slova) else dl
        f1 = kuski[-1]["f1"]
        zhivoi = max(0, min(int(HVOST * fps), int(po * fps) - f1))
        kadry = [(k["f0"], k["f1"] - k["f0"]) for k in kuski]
        kadry[-1] = (kadry[-1][0], kadry[-1][1] + zhivoi)
        zamri = round(HVOST * fps) - zhivoi
        fl = okno(a, sv)
        print(f"картинка: режу запись, {len(kadry)} кусков…", flush=True)
        with tempfile.TemporaryDirectory() as tmp:  # каждый кусок — своим заходом: длинная запись не читается целиком и не съедает память
            for i, (f0, n) in enumerate(kadry):
                n += zamri if i == len(kadry) - 1 else 0
                subprocess.run([*ff, "-hwaccel", "auto", "-ss", f"{f0 / fps:.4f}", "-i", a.video, "-vf", f"fps={fps}:start_time=0,{fl},tpad=stop=-1:stop_mode=clone",
                                "-frames:v", str(n), "-an", "-map", "0:v:0", "-map_metadata", "-1", "-r", str(fps), "-video_track_timescale", "90000",
                                "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-g", "10", "-pix_fmt", "yuv420p",
                                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", os.path.join(tmp, f"k{i:03d}.mp4")], check=True)
            pathlib.Path(tmp, "l.txt").write_text("".join(f"file 'k{i:03d}.mp4'\n" for i in range(len(kadry))), encoding="utf-8")
            subprocess.run([*ff, "-f", "concat", "-i", os.path.join(tmp, "l.txt"), "-c", "copy", str(dv / "public" / "clips" / "zapis.mp4")], check=True)
    nastroit_reel(dv)
    import plan
    plan.zagotovka(dv / "src", a.ton, zanovo=True)
    kontrol(dv, novye)
    print(f"готово: {dv}. Послушай {papka / 'голос.wav'}: стыки не должны глотать слова")


def kontrol(dv, nado):
    """Нарезку ещё раз слушает «слух»: отрубленный слог или съеденное слово видно по тексту, а не на сдаче."""
    import sluh
    from tishina import chisto
    if not sluh.est():
        return
    lat = str.maketrans(dict(zip("abcdefghijklmnopqrstuvwxyz", "а б к д е ф г х и ж к л м н о п к р с т у в в кс й з".split())))  # чужие слова модель пишет то латиницей, то вперемешку
    bukvy = lambda w: chisto(w["text"]).translate(lat)
    est = [bukvy(w) for w in sluh.raspoznat(str(dv / "public" / "voice.wav"))]
    b, hoz = "".join(bukvy(w) for w in nado), [i for i, w in enumerate(nado) for _ in bukvy(w)]
    sov = [0] * len(nado)
    for m in difflib.SequenceMatcher(None, b, "".join(est), autojunk=False).get_matching_blocks():
        for k in range(m.size):
            sov[hoz[m.a + k]] += 1
    dolya = sum(sov) / max(1, len(b))
    if dolya < 0.6:  # другой язык: «слух» его не знает, судить не может
        print("контроль на слух пропущен: речь не на кыргызском и не на русском"); return
    ploho = [i for i, w in enumerate(nado) if sov[i] < 0.6 * len(bukvy(w)) and not re.search(r"\d", w["text"])]  # цифры на слух — слова
    print(f"контроль на слух: {dolya:.0%} букв на месте" + ("" if ploho else ", слова целые"))
    for i in ploho:
        print(f"      ! {nado[i]['start']:.2f} с ролика: «{nado[i]['text']}» слышно плохо (… {' '.join(w['text'] for w in nado[max(0, i - 2):i + 2])} …) — переслушай, сдвинь границу «@» или возьми другой дубль")


def nastroit_reel(dv):
    """Голос включить; демо-сцену шаблона заменить стартовой для живой записи (Zhivoe.tsx), свою сцену ролика не трогать."""
    s = dv / "src" / "settings.ts"
    t = s.read_text(encoding="utf-8")
    s.write_text(re.sub(r"(\bvoice:\s*)false", r"\1true", t), encoding="utf-8")
    r, z = dv / "src" / "Reel.tsx", dv / "src" / "Zhivoe.tsx"
    if not r.exists() or "Это демо" in r.read_text(encoding="utf-8"):
        if not z.exists():  # движок из старого шаблона
            shab = _env.ROOT / "шаблон" / "src"
            shutil.copy(shab / "Zhivoe.tsx", z)
            print("! папка ролика со старым движком: звуки плана в ней промолчат. Лучше завести новую (rolik.py new) и нарезать туда")
        r.write_text('// Ролик из живой записи: сцену ведёт src/plan.json. Нужна своя — замени этот файл.\nexport { Zhivoe as Reel } from "./Zhivoe";\n', encoding="utf-8")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(dest="cmd", required=True)
p = sub.add_parser("slova"); p.add_argument("video"); p.add_argument("-o", default="words.json"); p.add_argument("--chem", default="sluh", choices=["sluh", "whisper"])
p.add_argument("--tekst"); p.add_argument("--lang"); p.add_argument("--model", default="small"); p.set_defaults(fn=slova)
p = sub.add_parser("tekst"); p.add_argument("words"); p.set_defaults(fn=tekst)
p = sub.add_parser("dubli"); p.add_argument("words"); p.set_defaults(fn=dubli)
p = sub.add_parser("rez"); p.add_argument("video"); p.add_argument("words"); p.add_argument("--dvizhok", required=True)
p.add_argument("--format", default="vertical", choices=["vertical", "horizontal"]); p.add_argument("--frazy"); p.add_argument("--ubrat", default="")
p.add_argument("--pauza", type=float, default=0.16); p.add_argument("--zapas", type=float, help=argparse.SUPPRESS)  # запас теперь считается по тишине
p.add_argument("--fokus"); p.add_argument("--kadr"); p.add_argument("--golos", action="store_true"); p.add_argument("--fps", type=int, choices=[24, 25, 30]); p.add_argument("--ton", choices=["dinamichno", "sredne", "spokoyno"])
p.add_argument("--proverka", action="store_true"); p.set_defaults(fn=rez)
a = ap.parse_args()
a.fn(a)
