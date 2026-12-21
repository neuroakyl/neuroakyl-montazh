"""Б-роллы с YouTube и Pinterest: поиск, скачивание отрезка, лист превью для выбора.

  python3 -I broll.py yt "autophagy animation" OUT_DIR [-n 4] [--len 6]
      ищет на YouTube, у каждого кандидата качает отрезок --len с из середины ролика
  python3 -I broll.py ytcut VIDEO_ID OUT.mp4 --at 63 --len 5
      точный отрезок из конкретного ролика
  python3 -I broll.py pin "empty plate" OUT_DIR [-n 4]
      ищет пины-видео через DuckDuckGo и качает их целиком (они короткие)
  python3 -I broll.py pix "factory conveyor" OUT_DIR [-n 6] [--min-w 1920] [--orient horizontal|vertical|all] [--photo]
      Pixabay API (ключ PIXABAY_KEY в .env): видео large/medium целиком, --photo — фото largeImageURL. -n максимум 20
  python3 -I broll.py mix "factory" OUT_DIR [-n 8]
      Mixkit без ключа. Сначала только лист превью с номерами (лёгкие копии, полминуты) — посмотреть глазами и выбрать
  python3 -I broll.py mix "factory" OUT_DIR --vzyat 2,5
      скачать выбранные номера в полном качестве (1080, нет — 720);  --srazu — качать первые -n без выбора
  python3 -I broll.py polozhit КЛИП.mp4 ДВИЖОК [--at 2 --len 4] [--imya barber]
      отрезок клипа → <движок>/public/clips/<имя>.mp4: кадр 9:16, частота как у ролика (без рывков), без звука.
      В плане монтажа это kadr "broll:<имя>.mp4"
  python3 -I broll.py all "запрос" OUT_DIR [-n 4]
      pix + mix + yt с одним запросом и сразу лист превью
  python3 -I broll.py sheet OUT_DIR
      лист превью: по 3 кадра с каждого клипа, строка N = N-й файл из списка

YouTube часто требует куки (бот-блок): путь к экспорту cookies.txt — YT_COOKIES в .env (необязательно).
Лицензии: Pixabay и Mixkit — бесплатная лицензия, указание автора необязательно, но автор (user) сохраняется в sources.json.
Pixabay API: до 100 запросов в минуту, массовых выкачек не делать (-n по умолчанию 6, максимум 20).
Каждый скачанный клип пишется в OUT_DIR/sources.json: откуда, какой отрезок.
"""
import argparse, json, pathlib, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

import sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import _env
YTDLP = _env.ytdlp()
COOKIES = _env.cookies()
JS = None  # флаг Node для yt-dlp, считается при первом скачивании
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"


def log_source(out_dir, name, info):
    p = pathlib.Path(out_dir) / "sources.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    data[name] = info
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


# в названиях платных стоков почти всегда вотермарка — такие не берём
BAD = ("shutterstock", "storyblocks", "pond5", "envato", "istock", "getty", "preview", "watermark", "adobe stock",
       "artgrid", "motion array", "videohive", "dreamstime", "depositphotos", "123rf", "alamy", "microstock",
       # не для семейной аудитории и чужое: йога/фитнес с девушками, откровенное, мультики, кино
       "yoga", "pilates", "bikini", "sexy", "hot ", "babes", "workout", "fitness girl", "cartoon", "movieclips", "scene (")


def height(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True).stdout.strip()
    return int(re.sub(r"\D", "", r.splitlines()[0]) or 0) if r else 0  # ffprobe бывает отдаёт «1080,»


def yt_search(query, n, max_dur=1200):
    out = subprocess.run([YTDLP, "--flat-playlist", "--no-warnings", "--print",
                          "%(id)s\t%(duration)s\t%(title)s", f"ytsearch{n * 3}:{query}"],
                         capture_output=True, text=True).stdout
    res = []
    for line in out.splitlines():
        vid, dur, title = (line.split("\t") + ["", ""])[:3]
        try:
            dur = float(dur)
        except ValueError:
            continue
        if 15 <= dur <= max_dur and not any(b in title.lower() for b in BAD):
            res.append((vid, dur, title))
    if not res:
        print("  - YouTube: ничего не подошло (нужны ролики от 15 с до 20 мин). Уточни запрос, добавь footage / b-roll, или возьми кусок: ytcut ID OUT --at N", file=sys.stderr)
    return res[:n]


def yt_cut(vid, out, at, length):
    out = pathlib.Path(out)
    tmp = out.with_suffix(".src.mp4")
    global JS
    if JS is None:
        JS = _env.yt_js(YTDLP)
    cmd = [YTDLP, "-q", "--no-warnings", *JS, *(["--cookies", COOKIES] if COOKIES else []),
                        # лучшее по разрешению до 1080p в любом контейнере (mp4-фильтр отдавал 240p)
                        "-f", "bv*/b", "-S", "res:1080",
                        "--download-sections", f"*{at:.1f}-{at + length:.1f}",
                        "--force-keyframes-at-cuts", "-o", str(tmp),
                        f"https://www.youtube.com/watch?v={vid}"]
    for _ in range(2):  # YouTube иногда обрывает кусок или отдаёт пустой файл — вторая попытка обычно проходит
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp.exists() and not height(tmp):
            tmp.unlink()
        if tmp.exists() or "needs to be reloaded" in r.stderr or "not a bot" in r.stderr:
            break
    if not tmp.exists():
        print(f"  ! {vid}: {r.stderr.strip()[-200:] or 'пустой кусок, бери другой клип'}", file=sys.stderr)
        if "needs to be reloaded" in r.stderr:
            print("  ! yt-dlp устарел (Python 3.9): запусти install.py монтажа ещё раз — он поставит свежий в .venv-yt", file=sys.stderr)
        return False
    # только видео, без звука; ровный кадр 25 fps — Remotion так быстрее
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-an", "-r", "25",
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    str(out)])
    tmp.unlink(missing_ok=True)
    return out.exists()


def pin_search(query, n):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(f"site:pinterest.com/pin {query} video")
    html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode()
    ids = []
    for m in re.findall(r"pinterest\.[a-z.]+/pin/(\d{6,})", html):
        if m not in ids:
            ids.append(m)
    return ids[: n * 2]


def pin_get(pin_id, out):
    tmp = pathlib.Path(out).with_suffix(".src.mp4")
    subprocess.run([YTDLP, "-q", "--no-warnings", "-o", str(tmp),
                    f"https://www.pinterest.com/pin/{pin_id}/"], capture_output=True)
    if not tmp.exists():
        return False
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-an", "-r", "25", "-c:v", "libx264",
                    "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)])
    tmp.unlink(missing_ok=True)
    return pathlib.Path(out).exists()


def duration(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True).stdout.strip()
    return float(r or 0)


def _get(url, retry=True):
    """GET с UA; при 429 ждёт минуту и повторяет один раз."""
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
    except urllib.error.HTTPError as e:
        if e.code == 429 and retry:
            print("  429: жду 65 с", file=sys.stderr)
            time.sleep(65)
            return _get(url, False)
        raise


def _download(url, out):
    out = pathlib.Path(out)
    tmp = out.with_suffix(out.suffix + ".part")
    tmp.write_bytes(_get(url))
    tmp.rename(out)


def pix(query, out_dir, n, min_w, orient, photo):
    n = max(1, min(n, 20))
    key = _env.key("PIXABAY_KEY")
    q = urllib.parse.quote_plus(query[:100])
    if photo:
        url = f"https://pixabay.com/api/?key={key}&q={q}&image_type=photo&safesearch=true&per_page={min(max(n * 3, 10), 50)}"
    else:
        url = f"https://pixabay.com/api/videos/?key={key}&q={q}&safesearch=true&per_page={min(max(n * 3, 10), 50)}"
    hits = json.loads(_get(url)).get("hits", [])
    got = 0
    for h in hits:
        if got >= n:
            break
        # сгенерированное ИИ на Pixabay на глаз не отличить (ролик 75: панелька, сварщик, портрет) — берём только живые кадры
        if "ai generated" in (h.get("tags") or "").lower() or "ai-generated" in (h.get("tags") or "").lower():
            continue
        if photo:
            w, hh, link, ext = h.get("imageWidth", 0), h.get("imageHeight", 0), h.get("largeImageURL"), "jpg"
            dur = None
        else:
            v = h.get("videos", {})
            c = next((v[k] for k in ("large", "medium") if v.get(k, {}).get("url") and v[k].get("width", 0) >= min_w), None)
            if not c:
                continue
            w, hh, link, ext, dur = c["width"], c["height"], c["url"], "mp4", h.get("duration")
        o = "horizontal" if w >= hh else "vertical"
        if orient != "all" and o != orient:
            continue
        name = f"pix-{h['id']}.{ext}"
        _download(link, pathlib.Path(out_dir) / name)
        log_source(out_dir, name, {"source": "pixabay", "id": h["id"], "pageURL": h.get("pageURL"), "tags": h.get("tags"),
                                   "user": h.get("user"), "duration": dur, "size": f"{w}x{hh}"})
        print(f"{name}\t{w}x{hh}\t{h.get('user')}\t{h.get('tags', '')[:50]}")
        got += 1
    if not got:
        print("  pixabay: ничего не подошло под фильтры", file=sys.stderr)
    return got


def mix_spisok(query):
    """→ ([id…], {id: страница}) со страницы раздела Mixkit"""
    slug = re.sub(r"[^\w]+", "-", query.lower()).strip("-")
    html = _get(f"https://mixkit.co/free-stock-video/{urllib.parse.quote(slug)}/").decode("utf8", "replace")
    pages = {}
    for m in re.findall(r"(/free-stock-video/[a-z0-9-]+?-(\d+)/)", html):
        pages.setdefault(m[1], "https://mixkit.co" + m[0])
    ids = []
    for i in re.findall(r"assets\.mixkit\.co/videos/(\d+)/\1-\d+\.mp4", html):
        if i not in ids:
            ids.append(i)
    return ids, pages


def mix_prevyu(query, out_dir, n):
    """Лёгкие копии (360p) и лист: выбирать глазами до загрузки. Полный клип весит десятки мегабайт, а годится один из пяти."""
    d = pathlib.Path(out_dir) / "_превью"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*"):
        f.unlink()
    try:
        ids, pages = mix_spisok(query)
    except urllib.error.HTTPError as e:
        sys.exit(f"✗ Mixkit: раздел «{query}» не открылся ({e.code}). Одно-два слова по-английски: city, family dinner, money")
    vzyal = []
    for i in ids[:n]:
        try:
            _download(f"https://assets.mixkit.co/videos/{i}/{i}-360.mp4", d / f"{len(vzyal) + 1:02d}-{i}.mp4")
            vzyal.append(i)
        except (urllib.error.URLError, TimeoutError):
            continue
    if not vzyal:
        sys.exit(f"✗ Mixkit по запросу «{query}» ничего не отдал. Попробуй другое слово по-английски или broll.py pix (ключ PIXABAY_KEY)")
    (d / "список.json").write_text(json.dumps({"query": query, "ids": vzyal, "pages": pages}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("лист превью: " + str(sheet(d, pechat=False)) + "\nстрока листа = номер, по три кадра с клипа:")
    for k, i in enumerate(vzyal, 1):
        name = re.search(r"/([a-z0-9-]+)-\d+/$", pages.get(i, ""))
        print(f"{k:3}. {name.group(1).replace('-', ' ') if name else i}  ({duration(next(d.glob(f'{k:02d}-*.mp4'))):.0f} с)")
    print(f'скачать нужные: python3 -I инструменты/broll.py mix "{query}" "{out_dir}" --vzyat 1,3')


def mix(query, out_dir, n, nomera=None):
    if nomera:
        f = pathlib.Path(out_dir) / "_превью" / "список.json"
        if not f.exists():
            sys.exit(f"✗ сначала лист превью: broll.py mix \"{query}\" \"{out_dir}\"")
        s = json.loads(f.read_text(encoding="utf-8"))
        plohie = [x for x in nomera if not 1 <= x <= len(s["ids"])]
        if s["query"] != query or plohie:
            sys.exit(f"✗ в листе «{s['query']}» номера 1–{len(s['ids'])}" + (f", а {plohie} там нет" if plohie else f", а просишь «{query}»: сделай лист заново"))
        ids, pages = [s["ids"][x - 1] for x in nomera], s["pages"]
        n = len(ids)
    else:
        ids, pages = mix_spisok(query)
    got = 0
    for i in ids:
        if got >= n:
            break
        for q in ("1080", "720"):
            u = f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4"
            try:
                urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": UA}), timeout=30)
            except urllib.error.HTTPError:
                continue
            name = f"mix-{i}.mp4"
            _download(u, pathlib.Path(out_dir) / name)
            log_source(out_dir, name, {"source": "mixkit", "id": i, "pageURL": pages.get(i), "quality": q, "src": u})
            print(f"{name}\t{q}p\t{pages.get(i, '')}")
            got += 1
            break
    if not got:
        print("  mixkit: ссылки на ролики не найдены", file=sys.stderr)
    return got


def polozhit(klip, dvizhok, at, length, imya):
    """Отрезок стока в движок ролика. Частоту подгоняем скоростью (24 → 25, 30 → 25): у стока нет речи, а повтор или пропуск кадров виден рывками."""
    dv = pathlib.Path(dvizhok)
    if not (dv / "src" / "lib.ts").exists():
        sys.exit(f"✗ {dv}: это не папка движка ролика (нет src/lib.ts)")
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate,width,height", "-of", "json", str(klip)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"✗ не читается {klip}: {r.stderr.strip()[-200:]}")
    s = json.loads(r.stdout)["streams"][0]
    a, _, b = s["avg_frame_rate"].partition("/")
    f0 = float(a) / float(b or 1)
    ch = dv / "src" / "chastota.json"
    m = re.search(r"export const FPS = (\d+)", (dv / "src" / "lib.ts").read_text(encoding="utf-8"))
    fps = json.loads(ch.read_text(encoding="utf-8"))["fps"] if ch.exists() else int(m.group(1)) if m else 30
    k = max(1, round(f0 / fps))      # 50 и 60 кадров — берём каждый второй
    skorost = fps * k / f0           # 30 → 25 = чуть медленнее, 24 → 25 = чуть быстрее
    out = dv / "public" / "clips" / f"{imya or pathlib.Path(klip).stem}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", *(["-t", f"{length * skorost + 0.2:.2f}"] if length else []), "-i", str(klip), "-an", "-map", "0:v:0",
                    "-vf", f"setpts=(PTS-STARTPTS)/{skorost:.6f},fps={fps},scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos:out_color_matrix=bt709:out_range=tv,"
                           "crop=1080:1920,setsar=1", *(["-frames:v", str(round(length * fps))] if length else []),
                    "-r", str(fps), "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-g", "10", "-pix_fmt", "yuv420p",
                    "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(out)], check=True)
    uvel = max(1080 / s["width"], 1920 / s["height"])
    print(f"{out.name}: {duration(out):.1f} с, {fps} к/с → kadr \"broll:{out.name}\""
          + (f"\n! увеличен в {uvel:.1f} раза — может мылить, посмотри кадр" if uvel > 1.8 else ""))


def sheet(out_dir, pechat=True):
    d = pathlib.Path(out_dir)
    clips = sorted(p for p in d.glob("*.mp4") if not p.name.endswith(".src.mp4"))
    rows = []
    for c in clips:
        dur = duration(c)
        tiles = []
        for k, frac in enumerate((0.15, 0.5, 0.85)):
            t = d / f".t_{c.stem}_{k}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * frac:.2f}", "-i", str(c), "-frames:v", "1",
                            "-vf", "scale=320:320:force_original_aspect_ratio=decrease,pad=320:320:(ow-iw)/2:(oh-ih)/2",
                            str(t)])
            tiles.append(t)
        row = d / f".row_{c.stem}.jpg"
        # в homebrew-ffmpeg нет drawtext: подписей на листе нет, порядок строк печатаем списком
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sum([["-i", str(t)] for t in tiles], []), "-filter_complex",
                        "hstack=3", str(row)])
        rows.append(row)
        for t in tiles:
            t.unlink(missing_ok=True)
    if not rows:
        sys.exit("нет клипов")
    out = d / "_sheet.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *sum([["-i", str(r)] for r in rows], []), "-filter_complex",
                    f"vstack={len(rows)}" if len(rows) > 1 else "null", str(out)])
    for r in rows:
        r.unlink(missing_ok=True)
    if pechat:
        for i, c in enumerate(clips, 1):
            print(f"{i}. {c.name}")
        print(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["yt", "ytcut", "pin", "sheet", "pix", "mix", "all", "polozhit"])
    ap.add_argument("a"); ap.add_argument("b", nargs="?")
    ap.add_argument("-n", type=int)
    ap.add_argument("--len", type=float)
    ap.add_argument("--vzyat", help="mix: номера с листа превью через запятую"); ap.add_argument("--srazu", action="store_true", help="mix: качать без листа")
    ap.add_argument("--imya", help="polozhit: имя клипа в движке")
    ap.add_argument("--at", type=float, default=0)
    ap.add_argument("--min-w", type=int, default=1920)
    ap.add_argument("--orient", choices=["horizontal", "vertical", "all"], default="all")
    ap.add_argument("--photo", action="store_true")
    a = ap.parse_args()
    if a.cmd == "sheet":
        sheet(a.a)
        return
    if not a.b:
        ap.error(f"{a.cmd}: нужен второй путь — куда положить")
    if a.cmd == "polozhit":
        return polozhit(a.a, a.b, a.at, a.len, a.imya)
    n_svoi, a.n, a.len = a.n, a.n or 4, a.len or 6
    if a.cmd == "ytcut":
        ok = yt_cut(a.a, a.b, a.at, a.len)
        if ok:
            log_source(pathlib.Path(a.b).parent, pathlib.Path(a.b).name,
                       {"src": f"https://www.youtube.com/watch?v={a.a}", "at": a.at, "len": a.len})
        return print("ok" if ok else "fail")
    out_dir = pathlib.Path(a.b)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"\W+", "-", a.a.lower()).strip("-")[:30]
    if a.cmd == "pix":
        return pix(a.a, out_dir, a.n, a.min_w, a.orient, a.photo)
    if a.cmd == "mix" and (a.vzyat or a.srazu):
        return mix(a.a, out_dir, n_svoi or 6, [int(x) for x in a.vzyat.split(",")] if a.vzyat else None)
    if a.cmd == "mix":
        return mix_prevyu(a.a, out_dir, n_svoi or 8)
    if a.cmd == "all":
        for f, args in ((pix, (a.a, out_dir, a.n, a.min_w, a.orient, False)), (mix, (a.a, out_dir, a.n))):
            try:
                f(*args)
            except Exception as e:
                print(f"  ! {f.__name__}: {e}", file=sys.stderr)
        for i, (vid, dur, title) in enumerate(yt_search(a.a, a.n)):
            at = max(2.0, dur * 0.35)
            name = f"yt-{slug}-{i}.mp4"
            if yt_cut(vid, out_dir / name, at, a.len) and height(out_dir / name) < 720:
                (out_dir / name).unlink()
                continue
            if (out_dir / name).exists():
                log_source(out_dir, name, {"src": f"https://www.youtube.com/watch?v={vid}", "title": title, "at": round(at, 1), "len": a.len})
                print(f"{name}\t{vid}\t{title[:70]}")
        sheet(out_dir)
        return
    if a.cmd == "yt":
        for i, (vid, dur, title) in enumerate(yt_search(a.a, a.n)):
            at = max(2.0, dur * 0.35)
            name = f"yt-{slug}-{i}.mp4"
            if yt_cut(vid, out_dir / name, at, a.len) and height(out_dir / name) < 720:
                (out_dir / name).unlink()  # мыло в карточку не берём
                print(f"  - {vid}: ниже 720p, пропуск")
                continue
            if (out_dir / name).exists():
                log_source(out_dir, name, {"src": f"https://www.youtube.com/watch?v={vid}", "title": title,
                                           "at": round(at, 1), "len": a.len})
                print(f"{name}\t{vid}\t{title[:70]}")
    else:
        got = 0
        for pid in pin_search(a.a, a.n):
            name = f"pin-{slug}-{got}.mp4"
            if pin_get(pid, out_dir / name):
                log_source(out_dir, name, {"src": f"https://www.pinterest.com/pin/{pid}/"})
                print(f"{name}\t{pid}\t{duration(out_dir / name):.1f}s")
                got += 1
            if got >= a.n:
                break


if __name__ == "__main__":
    main()
