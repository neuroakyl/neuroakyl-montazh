"""Первые секунды ролика: начало без приветствия и разгона, короткая первая фраза. Mac и Windows.

  python3 -I инструменты/hook.py ПАПКА_src        отдельно; proverka.py (и deliver.py) зовёт сам

Читает src/words.json (слова с временем). Ловит:
  ОШИБКА     ролик начинается с приветствия («Привет», «Саламатсызбы», «Всем салам»)
  ОШИБКА     в первой фразе разгон или представление («сегодня расскажу», «в этом видео», «меня зовут», «менин атым»)
  замечание  первая фраза длиннее 14 слов или 5,5 с: начало затянуто
Крупный текст на экране в первую секунду проверяет tekst.py (нужны кадры). Смысл хука (конкретика, обещание
не больше, чем даёт ролик, речь не повторяет заголовок) код не видит — это критик.
Откуда правила: память hook-first-3-seconds и разбор гайдов potapovfx (08.12.2026).
"""
import json, pathlib, re, sys

STROGO = {"привет", "приветствую", "здравствуйте", "здравствуй", "саламатсызбы", "саламатсыздарбы", "саламатсыңарбы",
          "ассалому", "ассаламу", "ассалам"}
MYAGKO = {"салам", "саламдар"}  # «Салам бербеген адам…» — тема, а не приветствие: считаем только с обращением или знаком
POSLE = {"всем", "друзья", "достор", "алейкум", "алейкум.", "баарыңарга", "баарыңыздарга", "урматтуу", "туугандар", "ребята"}
RAZGON = re.compile(r"(сегодня|сейчас|в этом (видео|ролике)|бүгүн|азыр|бул (видеодо|роликте))\b.{0,30}?"
                    r"(расскажу|покажу|поговорим|разбер[её]м|объясню|айтып бер|көрсөт|сүйлөшөбүз|түшүндүр)", re.I)
IMYA = re.compile(r"\b(меня зовут|менин атым|с вами\b|сиздер менен)", re.I)
MAX_SLOV, MAX_SEK = 14, 5.5  # на 60 наших роликах (09.12.2026) залетевшие начинаются фразой в 9–12 слов: ловим только затянутое


def chisto(s):
    return re.sub(r"[^\w\s-]", "", s.lower(), flags=re.U).strip()


def pervaya_fraza(words):
    """Слова до первого конца предложения или паузы от 0,35 с (не больше 16)."""
    out = []
    for i, w in enumerate(words[:16]):
        out.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if re.search(r"[.!?…]$", w["text"]) or (nxt and nxt["start"] - w["end"] >= 0.35):
            break
    return out


def proverit_hook(src):
    """→ (ошибки, замечания). Нет words.json — пусто: проверять нечего."""
    p = pathlib.Path(src) / "words.json"
    if not p.exists():
        return [], []
    try:
        words = [w for w in json.loads(p.read_text(encoding="utf-8")) if w.get("text", "").strip()]
    except Exception:
        return [], []
    if not words:
        return [], []
    errs, warns = [], []
    fr = pervaya_fraza(words)
    tekst = " ".join(w["text"] for w in fr)
    w0 = chisto(fr[0]["text"])
    w1 = chisto(fr[1]["text"]) if len(fr) > 1 else ""
    w2 = chisto(fr[2]["text"]) if len(fr) > 2 else ""
    privet = (w0 in STROGO or (w0 == "всем" and (w1 in STROGO or w1 in MYAGKO))
              or (w0 in MYAGKO and (w1 in POSLE or re.search(r"[,!.]$", fr[0]["text"])))
              or (w0 in ("добрый", "доброе", "кутман") and w1 in ("день", "вечер", "утро", "күн", "кеч", "таң"))
              or (w0 == "ассалому" or w2 == "алейкум"))
    if privet:
        errs.append(f"ролик начинается с приветствия («{tekst[:50]}»): первые слова — тема или зритель, без «привет»")
    if RAZGON.search(tekst):
        errs.append(f"в первой фразе разгон («{RAZGON.search(tekst).group(0)}»): не обещать рассказать, а сразу говорить")
    if IMYA.search(tekst):
        errs.append(f"в первой фразе представление («{IMYA.search(tekst).group(0)}»): кто ты — зрителю в начале неважно")
    dl = fr[-1]["end"] - fr[0]["start"]
    if len(fr) > MAX_SLOV or dl > MAX_SEK:
        warns.append(f"первая фраза {len(fr)} слов, {dl:.1f} с («{tekst[:60]}…»): начало затянуто, тема должна прозвучать в первые 3 с")
    return errs, warns


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    e, w = proverit_hook(sys.argv[1])
    for x in e:
        print("ОШИБКА  " + x)
    for x in w:
        print("замечание  " + x)
    print("хук: " + ("есть ошибки" if e else "ошибок нет"))
    sys.exit(1 if e else 0)
