"""Сдача ролика: обложка первыми 0,1 с, звук −14 LUFS (истинный пик −1 дБ), цвет обложки = цвет ролика. Mac и Windows.

  python инструменты/deliver.py видео.mp4 звук.wav обложка.jpg ВЫХОД.mp4 [--src ПАПКА_src] [--telo body.mp4] [--prinyat "причина"] [--kod-ok "причина"]
Перед сдачей — proverka.py (текст в безопасных зонах, стоп-кадр у концовки, частота клипов, дешёвые звуки). Есть ОШИБКИ — ролик не сдаётся;
обойти можно только явно: --prinyat "почему так задумано" (причина пишется в лог рядом с роликом).
Свежесть кода (с --src): любой файл в src новее тела ролика (body.mp4 рядом с видео, иначе само видео, иначе --telo) — правка не попала
в рендер, сдача останавливается «код новее рендера — перерендерь». --prinyat это НЕ обходит (06.12.2026, ролик 107: правка субтитров не
попала в видео, обход через --prinyat её спрятал). Только --kod-ok "причина" (правка не меняет картинку; причина — в лог рядом с роликом).
"""
import json, pathlib, subprocess, sys

v, a, c, o = sys.argv[1:5]
_opt = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _env  # noqa: E402,F401  ffmpeg из .venv движка
import proverka  # noqa: E402
_stale = proverka.svezhest_koda(v, _opt("--src"), _opt("--telo"))
if _stale:
    for _e in _stale:
        print("ОШИБКА  " + _e)
    if not _opt("--kod-ok"):
        sys.exit("ролик не сдан: код новее рендера — перерендерь тело и сдавай заново (--prinyat это не обходит; если правка не меняет картинку: --kod-ok \"причина\")")
    pathlib.Path(o).with_suffix(".kod-ok.txt").write_text("код новее рендера, принято: " + _opt("--kod-ok") + "\n" + "\n".join(_stale), encoding="utf-8")
_errs, _warns, _ = proverka.proverit(v, _opt("--src"))
for _e in _errs:
    print("ОШИБКА  " + _e)
for _w in _warns:
    print("замечание  " + _w)
if _errs:
    if not _opt("--prinyat"):
        sys.exit("ролик не сдан: не прошла проверка (proverka.py). Исправь ошибки или сдай явно с --prinyat \"причина\"")
    pathlib.Path(o).with_suffix(".proverka.txt").write_text("принято с ошибками: " + _opt("--prinyat") + "\n" + "\n".join(_errs), encoding="utf-8")
if not pathlib.Path(c).exists():
    sys.exit(f"нет обложки {c}: ролик без обложки не сдаём — python3 -I инструменты/oblozhka.py sdelat (SKILL.md §«Обложка»)")


def svoistva(f):
    """Размер и цвет картинки или видео. Рендер Remotion и jpeg — полный диапазон яркости и матрица bt601, съёмка и сток — обычный bt709."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,pix_fmt,color_range,color_space", "-of", "json", f],
                       capture_output=True, text=True)
    if r.returncode or not json.loads(r.stdout).get("streams"):
        sys.exit(f"не читается {f}: {r.stderr.strip()[-200:]}")
    s = json.loads(r.stdout)["streams"][0]
    polnyi = s.get("color_range") == "pc" or s.get("pix_fmt", "").startswith("yuvj")
    matrica = {"bt709": "bt709", "smpte170m": "bt601", "bt470bg": "bt601"}.get(s.get("color_space"), "bt601" if polnyi else "bt709")
    return s["width"], s["height"], f"in_range={'pc' if polnyi else 'tv'}:in_color_matrix={matrica}"


# Телефон и Instagram ждут обычный bt709. Обложка и ролик переводятся в него одинаково: раньше ffmpeg сжимал диапазон обложки
# второй раз, и первый кадр выходил темнее ролика.
VYHOD = "out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int+full_chroma_inp"
METKI = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
vw, vh, v_cvet = svoistva(v)
_, _, c_cvet = svoistva(c)
# первый проход: замер громкости
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", a, "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                   capture_output=True, text=True).stderr
m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
af = (f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
# второй проход: обложка поверх первых 0,1 с (shortest=1 — иначе зацикленная картинка тянет видео дальше звука)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, "-i", a, "-loop", "1", "-i", c, "-filter_complex",
                f"[0:v]scale={v_cvet}:{VYHOD},format=yuv420p[b];"
                f"[2:v]scale={vw}:{vh}:force_original_aspect_ratio=increase:{c_cvet}:{VYHOD},crop={vw}:{vh},format=yuv420p[c];"
                "[b][c]overlay=enable='lt(t,0.1)':shortest=1,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[v]",
                "-map", "[v]", "-map", "1:a", "-af", af, "-ar", "48000", "-c:v", "libx264", "-crf", "18", "-preset", "slow",
                "-pix_fmt", "yuv420p", *METKI, "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", o], check=True)
print("готово", o)
try:
    import status
    status.otmetit(proverka.najti_src(v, _opt("--src")), "сдан", pathlib.Path(o).name)
except Exception:
    pass
