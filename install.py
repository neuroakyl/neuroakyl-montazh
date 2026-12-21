"""Установка движка монтажа — Mac и Windows, без прав администратора. Запускает Claude Code (см. УСТАНОВКА.md).

  python3 install.py            библиотеки анимаций целиком (~0,5 ГБ)
  python3 install.py --light    только проверенные нужные файлы (~90 МБ)
  python3 install.py --full     то же, но пак монтажёра целиком (~2,3 ГБ + зелёные экраны yt), а не отборный (~350 МБ)
  python3 install.py --bez-paka   слабый интернет: без пака и библиотек-образцов (ffmpeg, Node, Remotion, карта 8 МБ); пак докачается позже тем же install.py

Всё ставится внутрь папки движка, в .venv/: Python-пакеты (yt-dlp, fonttools), ffmpeg (static-ffmpeg),
Node.js (nodeenv), пакеты Remotion в шаблон/. Повторный запуск безопасен: доставляет недостающее, ничего не удаляет.
"""
import os, pathlib, platform, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
WIN = platform.system() == "Windows"
VENV = ROOT / ".venv"
BIN = VENV / ("Scripts" if WIN else "bin")
EXE = ".exe" if WIN else ""
LIGHT = "--light" in sys.argv
FULL = "--full" in sys.argv
BEZ_PAKA = "--bez-paka" in sys.argv
fails = []


def ok(msg): print(f"  ✓ {msg}", flush=True)
def bad(msg): print(f"  ✗ {msg}", flush=True); fails.append(msg)
def run(cmd, **kw): return subprocess.run([str(c) for c in cmd], **kw)


def env():
    e = dict(os.environ)
    e["PATH"] = str(BIN) + os.pathsep + e.get("PATH", "")
    e["VIRTUAL_ENV"] = str(VENV)
    return e


print("1. Программы")
git = shutil.which("git")
ok(f"git") if git else bad("нет git: Mac — выполнить `xcode-select --install` и нажать «Установить»; Windows — `winget install --id Git.Git -e`")
ok(f"python {platform.python_version()}")
if sys.version_info < (3, 9):
    bad("нужен Python 3.9 или новее")
if fails:
    sys.exit("Поставь недостающее и запусти install.py ещё раз.")

print("2. Окружение движка (.venv/: Python-пакеты, ffmpeg, Node.js)")
if not (BIN / f"python{EXE}").exists():
    run([sys.executable, "-m", "venv", VENV], check=True)
py = BIN / f"python{EXE}"
run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], check=True)
run([py, "-m", "pip", "install", "-q", "--upgrade", "yt-dlp[default]", "fonttools", "static-ffmpeg", "nodeenv", "numpy", "pillow"], check=True)
ok("yt-dlp, fonttools")
# yt-dlp бросил Python 3.9 (системный на новом Mac): на нём YouTube отвечает «page needs to be reloaded» и Б-роллы не качаются.
# Тогда свежий yt-dlp — в отдельном .venv-yt на Python 3.12: uv ставится из PyPI и сам скачивает Python, без прав администратора.
if run([py, "-c", "import sys; sys.exit(sys.version_info < (3, 10))"]).returncode:
    YT, ue = ROOT / ".venv-yt", {k: v for k, v in env().items() if k != "VIRTUAL_ENV"}
    ue["UV_PYTHON_INSTALL_DIR"] = str(ROOT / ".uv-python")
    ytpy = YT / ("Scripts" if WIN else "bin") / f"python{EXE}"
    run([py, "-m", "pip", "install", "-q", "--upgrade", "uv"], env=ue)
    if not ytpy.exists():
        run([py, "-m", "uv", "venv", "-q", "--python", "3.12", YT], env=ue)
    r = run([py, "-m", "uv", "pip", "install", "-q", "--upgrade", "--python", ytpy, "yt-dlp[default]"], env=ue)
    ok("свежий yt-dlp для YouTube (.venv-yt, Python 3.12)") if r.returncode == 0 and ytpy.exists() else \
        bad("свежий yt-dlp не встал: Б-роллы с YouTube не скачаются (Mixkit, Pixabay и свои съёмки работают). Запусти install.py ещё раз")
# ffmpeg: static-ffmpeg качает сборку под систему; кладём ffmpeg/ffprobe рядом с python, чтобы они были в PATH окружения
out = run([BIN / f"static_ffmpeg_paths{EXE}"], capture_output=True, text=True, env=env()).stdout
paths = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
for name in ("ffmpeg", "ffprobe"):
    src, dst = pathlib.Path(paths.get(name.upper(), "")), BIN / f"{name}{EXE}"
    if src.exists():
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        shutil.copy2(src, dst)
ok("ffmpeg") if (BIN / f"ffmpeg{EXE}").exists() else bad("ffmpeg не поставился (static-ffmpeg)")
# Node.js внутрь .venv (nodeenv, готовая сборка с nodejs.org)
node = BIN / ("node.exe" if WIN else "node")
if not node.exists() and not (VENV / "Scripts" / "node.exe").exists():
    run([BIN / f"nodeenv{EXE}", "-p", "--prebuilt", "--node=22.12.0"], check=True, env=env())
# полный путь: на Windows subprocess ищет программу по PATH самого Python, а не по env=
node = next((p for p in (node, VENV / "Scripts" / "node.exe") if p.exists()), None) or shutil.which("node") or "node"
r = run([node, "-v"], capture_output=True, text=True, env=env())
ok(f"Node.js {r.stdout.strip()}") if r.returncode == 0 else bad("Node.js не запускается")

print("3. Движок (Remotion — шаблон/node_modules)")
npm = shutil.which("npm", path=env()["PATH"]) or "npm"
r = run([npm, "install", "--no-audit", "--no-fund", "--loglevel=error"], cwd=ROOT / "шаблон", env=env())
ok("Remotion") if r.returncode == 0 else bad("npm install в шаблон/ не прошёл")

print("3б. Спутниковая карта (шаблон/public/karta — глобус и витрины)")
# карта нужна всегда (~8 МБ): без kg.json шаблон не собирается, даже с --bez-paka
r = run([BIN / f"python{EXE}", "-I", ROOT / "инструменты" / "karta.py", "demo", ROOT / "шаблон" / "public"], capture_output=True, text=True)
if r is None: pass
elif r.returncode == 0: ok("глобус и материалы карты")
else: bad("карта не скачалась (нужен интернет): python3 -I инструменты/karta.py demo шаблон/public")

print("4. Библиотеки анимаций (внешнее/)" + (" — лёгкая версия" if LIGHT else " — целиком"))
if BEZ_PAKA:
    ok("пропускаю (--bez-paka): это образцы для Claude, рендеру они не нужны")
for line in ([] if BEZ_PAKA else (ROOT / "внешнее" / "ИСТОЧНИКИ.tsv").read_text(encoding="utf-8").splitlines()):
    if not line.strip() or line.startswith("#"):
        continue
    d, url, commit = line.split("\t")[:3]
    dest = ROOT / "внешнее" / d
    if dest.exists() and not (dest / ".git").exists():
        ok(f"{d} — уже лежит"); continue
    head = run(["git", "-C", dest, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if dest.exists() else ""
    if head == commit:
        ok(f"{d} — уже стоит"); continue
    dest.mkdir(parents=True, exist_ok=True)
    g = lambda *a, **kw: run(["git", "-C", dest, *a], capture_output=True, text=True, **kw)
    g("init", "-q")
    if g("remote", "add", "origin", url).returncode:
        g("remote", "set-url", "origin", url)
    if LIGHT:
        g("sparse-checkout", "set", "--no-cone", "--stdin", input=(ROOT / "внешнее" / "пути" / f"{d}.txt").read_text(encoding="utf-8"))
        filt = ["--filter=blob:none"]
    else:
        g("sparse-checkout", "disable")
        filt = []
    if g("fetch", "-q", "--depth", "1", *filt, "origin", commit).returncode == 0 and g("checkout", "-q", "FETCH_HEAD").returncode == 0:
        ok(f"{d} @ {commit[:7]}")
    else:
        bad(f"{d}: не скачался {url}")

print("4б. Пак монтажёра (звуки, засветки, переходы, элементы, текстуры, Lottie, шрифты)" + (" — полный" if FULL else " — отборный, ~350 МБ"))
print("    файлы качаются с оригинальных источников (Freesound, Kenney, Pixabay, LottieFiles, Google Fonts…), 5–30 минут")
r = None if BEZ_PAKA else run([BIN / f"python{EXE}", "-I", ROOT / "инструменты" / "pak.py", "install", "--all" if FULL else "--light"], env=env())
if r is None: ok("пропускаю (--bez-paka): ролики соберутся и без пака, звуков и засветок будет меньше")
elif r.returncode == 0: ok("пак: внешнее/пак/ (каталог.json, АВТОРЫ.md)")
else: bad("пак не поставился: повтори `python3 инструменты/pak.py install --light` (докачает с места)")

print("5. Личные настройки")
OBSHCHIE = pathlib.Path.home() / ".claude" / ".env"
for src, dst in (("local.example.md", "local.md"), (".env.example", ".env")):
    if dst == ".env" and OBSHCHIE.exists():
        ok("ключи: общий файл ~/.claude/.env (движок читает его сам)"); continue
    if not (ROOT / dst).exists():
        shutil.copy(ROOT / src, ROOT / dst); ok(f"создан {dst}")
    else:
        ok(f"{dst} уже есть")
run(["git", "-C", ROOT, "config", "core.hooksPath", ".githooks"], capture_output=True)
ok("проверка коммитов на ключи и личные данные")

print()
if fails:
    print("Есть ошибки:\n  " + "\n  ".join(fails)); sys.exit(1)
print("Готово. Команды движка запускать через окружение: " + ("`.venv\\Scripts\\activate`" if WIN else "`source .venv/bin/activate`") + ".")
