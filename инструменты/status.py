"""СТАТУС.md в папке ролика: что уже сделано и на чём остановились. Mac и Windows.

  python3 -I инструменты/status.py ПАПКА_src             показать: с этого начинать после перерыва, сжатия контекста, в новом чате
  python3 -I инструменты/status.py ПАПКА_src "заметка"   дописать строку руками: решение автора, чего ждём, что не трогать

Строки шагов пишут сами plan.py (план), proverka.py (проверка) и deliver.py (сдача): помнить про это не нужно.
Файл лежит рядом с ПЛАН.md. Он лёгкий и после сдачи остаётся в папке ролика как история.
"""
import datetime, pathlib, sys

DALSHE = {"план годен": "стайл-фреймы и обложка → показать автору", "план с ошибками": "исправить plan.json → plan.py proverka",
          "проверка без ошибок": "показать автору / deliver.py", "проверка с ошибками": "исправить ошибки → перерендер изменённых кусков → proverka.py",
          "сдан": "показать автору; после «пойдёт» — выкладка и уборка тяжёлого"}


def fayl(src):
    return pathlib.Path(src).resolve().parent.parent / "СТАТУС.md"


def otmetit(src, shag, podrobno=""):
    """Дописать строку. Никогда не роняет вызвавший инструмент."""
    try:
        if not src:
            return
        f = fayl(src)
        if not f.parent.is_dir():
            return
        stroka = f"- {datetime.datetime.now():%d.%m %H:%M} · {shag}"
        if podrobno:
            stroka += f" · {podrobno}"
        if shag in DALSHE:
            stroka += f" · дальше: {DALSHE[shag]}"
        old = f.read_text(encoding="utf-8").splitlines() if f.exists() else ["# Статус ролика (пишется сам; новые строки внизу)", ""]
        if old and old[-1].split(" · ", 1)[-1] == stroka.split(" · ", 1)[-1]:
            old[-1] = stroka  # тот же шаг с тем же итогом подряд — обновляем время, файл не растёт
        else:
            old.append(stroka)
        f.write_text("\n".join(old[:2] + old[2:][-60:]) + "\n", encoding="utf-8")
    except Exception:
        pass


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if len(sys.argv) > 2:
        otmetit(sys.argv[1], "заметка", " ".join(sys.argv[2:]))
    f = fayl(sys.argv[1])
    print(f.read_text(encoding="utf-8") if f.exists() else f"статуса ещё нет ({f}): ролик не дошёл до плана")
