"""Где в записи тихо и где в ней стоит фраза. Общая часть rezka.py: время слов у любой модели гуляет на 0,05–0,2 с, и разрез по нему
отрубает слоги. Поэтому слово показывает, ГДЕ резать, а сам разрез встаёт в ближайшую настоящую паузу записи. Нужен numpy (он в .venv движка)."""
import difflib, re, subprocess

import numpy as np

SR = 48000


def chisto(s):
    return re.sub(r"[^\w]", "", s.lower().replace("ё", "е"))


def zvuk(zapis):
    """Звук записи моно, отсчёты −1…1. Начало звука — по времени видео: на телефоне дорожки стартуют не вместе."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(zapis), "-vn", "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True)
    if r.returncode or len(r.stdout) < SR // 5:
        raise SystemExit(f"✗ в записи нет звука или она не читается: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


class Tishina:
    """Громкость окнами 20 мс; порог — между шумом комнаты и речью, у каждой записи свой."""
    H = 0.005

    def __init__(self, x):
        n, w = int(self.H * SR), int(0.02 * SR)
        y = np.append(x[0], x[1:] - 0.97 * x[:-1])  # без гула комнаты
        s = np.concatenate([[0], np.cumsum(y.astype(np.float64) ** 2)])
        c = np.arange(0, len(x), n)
        a, b = np.clip(c - w // 2, 0, len(x)), np.clip(c + w // 2, 0, len(x))
        self.db = 10 * np.log10((s[b] - s[a]) / np.maximum(b - a, 1) + 1e-10)
        self.porog = (np.percentile(self.db, 8) + np.percentile(self.db, 75)) / 2 - 3
        q = self.db < self.porog
        k = np.flatnonzero(np.diff(np.concatenate([[0], q.astype(int), [0]])))
        self.pauzy = [(i * self.H, j * self.H) for i, j in zip(k[::2], k[1::2]) if (j - i) * self.H >= 0.04]

    def tishe_vsego(self, a, b):
        i, j = int(a / self.H), max(int(a / self.H) + 1, int(b / self.H))
        return (i + int(np.argmin(self.db[i:j]))) * self.H

    def nachalo(self, t, ne_ranshe):
        """t — начало слова по модели: берём конец ближайшей паузы и 60 мс воздуха перед словом. → (секунда, нашлась ли пауза)"""
        k = [(a, b) for a, b in self.pauzy if b > max(ne_ranshe, t - 0.25) and b < t + (0.3 if a < t else 0.16)]
        if k:
            a, b = min(k, key=lambda p: abs(p[1] - t) - 0.5 * min(p[1] - p[0], 0.2))
            return max(a, b - 0.06, ne_ranshe), True
        return self.tishe_vsego(max(ne_ranshe, t - 0.12), t + 0.04), False

    def konec(self, t, ne_pozje, sled):
        """t — конец слова: начало ближайшей паузы и 80 мс хвоста, вдох после слова не берём;
        короткая тишина перед к, т, п — ещё не конец слова. → (секунда, нашлась ли пауза)"""
        k = [(a, b) for a, b in self.pauzy if b > t - 0.05 and t - 0.3 < a < min(ne_pozje, t + 0.16) and (b - a >= 0.08 or b >= ne_pozje)]
        if k:
            a, b = k[0]
            return min(b, a + 0.08, ne_pozje), True
        return self.tishe_vsego(t - 0.04, max(t, min(sled, t + 0.16))), False


def naiti(slova, nado, s, s_sekundy):
    """Место фразы в записи: сначала слово в слово, потом похоже (модель ослышалась). → ([(первое, последнее слово записи) на каждое слово], замечание)"""
    R = [chisto(w["text"]) for w in slova]
    celi = list(range(s, len(R))) if s_sekundy is None else [i for i in range(len(R)) if slova[i]["start"] >= s_sekundy - 0.4]

    def vse(i0s, tochno):
        luchshe = (0, None)
        for i in i0s:
            j, g = i, 0  # «ата-энелер» в тексте — одно слово, в записи два: склеиваем, пока не сойдётся длина
            gr = []
            for w in nado:
                k, sob = j, ""
                while k < len(R) and len(sob) < max(1, len(w) - (0 if tochno else 1)) and k - j < 4:  # 1 — иначе «я», «в», «и» рвут фразу
                    sob += R[k]
                    k += 1
                if not sob:
                    break
                g += (sob == w) if tochno else difflib.SequenceMatcher(None, sob, w).ratio()
                gr.append((j, k - 1))
                j = k
                if tochno and sob != w:
                    break
            if len(gr) == len(nado) and g / len(nado) > luchshe[0] + 1e-9:
                luchshe = (g / len(nado), gr)
            if tochno and luchshe[0] == 1:
                return luchshe
        return luchshe

    for mesto, i0s in (("", celi), ("раньше предыдущего куска", range(len(R)))):
        o, gr = vse(i0s, True)
        if o == 1:
            return gr, mesto
        o, gr = vse(i0s, False)
        if o >= 0.8:
            return gr, (mesto + " не слово в слово — переслушай").strip()
    return None, ""
