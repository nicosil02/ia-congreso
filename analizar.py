"""Estimacion distribucional (Liang et al. 2024) de la fraccion de exposiciones de
motivos redactadas con IA, por semestre.

Cada documento = presencia/ausencia de palabras en sus primeras N palabras (mismo
largo para humanos e IA, porque la presencia depende del largo). P(w) y Q(w) son la
probabilidad de que w aparezca en un texto humano (antes de ChatGPT) y en uno de IA.
Para un conjunto de textos se busca el alfa que maximiza
    sum log((1-alfa) P(doc) + alfa Q(doc)).
La mitad de los textos humanos pre-ChatGPT queda fuera de la referencia y sirve de
placebo (alfa debe salir ~0) y para validar mezclas conocidas.

    python analizar.py
"""
import csv, random, re
from collections import Counter
from pathlib import Path
import numpy as np
from secciones import partes

DATA = Path("data"); TXT = DATA / "textos"
CORTE = "2022-11-30"
N = 600            # palabras por documento
MIN_DF = 0.02      # vocabulario: palabras en >=2% de los docs de alguna referencia
PAL = re.compile(r"[a-záéíóúñü]+")


def bolsa(t):
    t = t.replace("**", "").replace("#", "").lower()
    return set(PAL.findall(" ".join(t.split()[:N])))


def humanos():
    filas = {r["id"]: r for m in DATA.glob("meta*.csv") for r in csv.DictReader(open(m, encoding="utf-8")) if r.get("id")}.values()
    out = []
    for r in filas:
        p = TXT / f"{r['id']}.txt"
        if not p.exists() or (r.get("ocr") == "1" and "--con-ocr" not in __import__("sys").argv):
            continue
        _, expo = partes(p.read_text(encoding="utf-8"))
        if len(expo.split()) >= N:
            out.append({**r, "bolsa": bolsa(expo)})
    return out


def frec(docs, vocab):
    c = Counter(w for d in docs for w in d if w in vocab)
    p = np.array([(c[w] + 1) / (len(docs) + 2) for w in vocab])
    return np.log(p), np.log1p(-p)


def logp(docs, vocab, idx, lp, lq):
    """log-verosimilitud de cada doc bajo una referencia (bernoulli por palabra)."""
    base = lq.sum()
    return np.array([base + sum(lp[idx[w]] - lq[idx[w]] for w in d if w in idx) for d in docs])


def alfa(lh, la):
    g = np.linspace(0, 1, 1001)
    ll = [np.logaddexp(np.log1p(-a + 1e-12) + lh, np.log(a + 1e-12) + la).sum() for a in g]
    return g[int(np.argmax(ll))]


def ic(lh, la, reps=200, seed=1):
    r = np.random.default_rng(seed); n = len(lh)
    v = sorted(alfa(lh[i], la[i]) for i in (r.integers(0, n, n) for _ in range(reps)))
    return v[int(.025 * reps)], v[int(.975 * reps)]


def main():
    hum = humanos()
    ia = [p.read_text(encoding="utf-8") for p in (DATA / "ia").glob("*/*.txt")]
    ia = [bolsa(t) for t in ia if len(t.split()) >= N - 50]  # mismo largo que los humanos
    random.Random(3).shuffle(ia)
    pre = [h for h in hum if h["fecha"] < CORTE]
    random.Random(5).shuffle(pre)
    ref_h, placebo = pre[: len(pre) // 2], pre[len(pre) // 2:]
    ref_a, val_a = ia[: int(len(ia) * .8)], ia[int(len(ia) * .8):]
    print(f"humanos con exposicion: {len(hum)} | ref humana {len(ref_h)} | ref IA {len(ref_a)} | IA validacion {len(val_a)}")

    df = Counter(w for d in [h["bolsa"] for h in ref_h] for w in d)
    da = Counter(w for d in ref_a for w in d)
    vocab = sorted(w for w in set(df) | set(da) if df[w] / len(ref_h) >= MIN_DF or da[w] / len(ref_a) >= MIN_DF)
    idx = {w: i for i, w in enumerate(vocab)}
    hp, hq = frec([h["bolsa"] for h in ref_h], vocab)
    ap_, aq = frec(ref_a, vocab)
    L = lambda docs: (logp(docs, vocab, idx, hp, hq), logp(docs, vocab, idx, ap_, aq))

    # validacion: mezclas conocidas de placebo humano + IA no vista
    print("\nvalidacion (mezcla real -> estimada)")
    pb = [h["bolsa"] for h in placebo]
    for f in (0, .05, .10, .20):
        k = min(int(round(f * len(pb) / (1 - f))) if f else 0, len(val_a))
        lh, la = L(pb + val_a[:k])
        print(f"  {k / (len(pb) + k):.3f} -> {alfa(lh, la):.3f}")

    # por semestre (los pre-ChatGPT solo con la mitad placebo)
    usar = placebo + [h for h in hum if h["fecha"] >= CORTE]
    sem = sorted({h["semestre"] for h in usar})
    out = [["semestre", "n", "alfa", "ic_bajo", "ic_alto"]]
    print("\nsemestre   n   alfa   IC95")
    for s in sem:
        d = [h["bolsa"] for h in usar if h["semestre"] == s]
        if len(d) < 20:
            continue
        lh, la = L(d)
        a = alfa(lh, la); lo, hi = ic(lh, la)
        out.append([s, len(d), a, lo, hi])
        print(f"{s}  {len(d):4d}  {a:.3f}  [{lo:.3f}, {hi:.3f}]")
    csv.writer(open(DATA / "alfa_semestre.csv", "w", newline="", encoding="utf-8")).writerows(out)


if __name__ == "__main__":
    main()
