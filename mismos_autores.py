"""Mismos congresistas (primer autor, Congreso 2021-2026) antes y despues de ChatGPT."""
import random
from collections import Counter
import analizar as A


def main():
    hum = [h for h in A.humanos() if h["periodo"] == "2021" and h.get("autores")]
    for h in hum:
        h["autor"] = h["autores"].split(";")[0].strip()
    antes = {h["autor"] for h in hum if h["fecha"] < A.CORTE}
    despues = {h["autor"] for h in hum if h["fecha"] >= "2025-01-01"}
    mismos = antes & despues
    print(f"congresistas con proyectos antes de ChatGPT y en 2025-26: {len(mismos)}")
    ia = [p.read_text(encoding="utf-8") for p in (A.DATA / "ia").glob("*/*.txt")]
    ia = [A.bolsa(t) for t in ia if len(t.split()) >= A.N - 50]
    random.Random(3).shuffle(ia)
    todos = A.humanos()
    pre = [h for h in todos if h["fecha"] < A.CORTE]; random.Random(5).shuffle(pre)
    ref_h = pre[: len(pre) // 2]; ref_a = ia[: int(len(ia) * .8)]
    ref_ids = {h["id"] for h in ref_h}
    df = Counter(w for h in ref_h for w in h["bolsa"]); da = Counter(w for d in ref_a for w in d)
    vocab = sorted(w for w in set(df) | set(da) if df[w] / len(ref_h) >= A.MIN_DF or da[w] / len(ref_a) >= A.MIN_DF)
    idx = {w: i for i, w in enumerate(vocab)}
    hp, hq = A.frec([h["bolsa"] for h in ref_h], vocab); ap, aq = A.frec(ref_a, vocab)
    grupos = {
        "mismos, antes de ChatGPT (fuera de la referencia)": [h for h in hum if h["autor"] in mismos and h["fecha"] < A.CORTE and h["id"] not in ref_ids],
        "mismos, 2023-2024": [h for h in hum if h["autor"] in mismos and "2023" <= h["fecha"][:4] <= "2024"],
        "mismos, 2025-2026": [h for h in hum if h["autor"] in mismos and h["fecha"] >= "2025-01-01"],
    }
    for k, g in grupos.items():
        d = [h["bolsa"] for h in g]
        lh, la = A.logp(d, vocab, idx, hp, hq), A.logp(d, vocab, idx, ap, aq)
        lo, hi = A.ic(lh, la)
        print(f"{k:<50} n={len(d):4d}  alfa={A.alfa(lh, la):.3f} [{lo:.3f}, {hi:.3f}]")


if __name__ == "__main__":
    main()
