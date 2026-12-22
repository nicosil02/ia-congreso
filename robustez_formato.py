"""Robustez: el nuevo formato de exposicion ("identificacion del problema", "problema publico")
puede parecerse a la IA. Se reestima alfa solo con proyectos que NO usan ese formato."""
import random, re
from pathlib import Path
import analizar as A
from secciones import partes

FMT = re.compile(r"(IDENTIFICACI[ÓO]N|PLANTEAMIENTO|DESCRIPCI[ÓO]N)\s+DEL\s+PROBLEMA|problema\s+p[úu]blico", re.I)


def main():
    hum = A.humanos()
    for h in hum:
        _, e = partes((A.TXT / f"{h['id']}.txt").read_text(encoding="utf-8"))
        h["fmt"] = bool(FMT.search(" ".join(e.split()[:A.N])))
    ia = [p.read_text(encoding="utf-8") for p in (A.DATA / "ia").glob("*/*.txt")]
    ia = [A.bolsa(t) for t in ia if len(t.split()) >= A.N - 50]
    random.Random(3).shuffle(ia)
    pre = [h for h in hum if h["fecha"] < A.CORTE]; random.Random(5).shuffle(pre)
    ref_h = pre[: len(pre) // 2]; ref_a = ia[: int(len(ia) * .8)]
    from collections import Counter
    df = Counter(w for h in ref_h for w in h["bolsa"]); da = Counter(w for d in ref_a for w in d)
    vocab = sorted(w for w in set(df) | set(da) if df[w] / len(ref_h) >= A.MIN_DF or da[w] / len(ref_a) >= A.MIN_DF)
    idx = {w: i for i, w in enumerate(vocab)}
    hp, hq = A.frec([h["bolsa"] for h in ref_h], vocab); ap, aq = A.frec(ref_a, vocab)
    print("semestre   todos            sin formato nuevo")
    for s in ["2024-S1", "2024-S2", "2025-S1", "2025-S2", "2026-S1", "2026-S2"]:
        out = []
        for grupo in ([h for h in hum if h["semestre"] == s], [h for h in hum if h["semestre"] == s and not h["fmt"]]):
            d = [h["bolsa"] for h in grupo]
            lh, la = A.logp(d, vocab, idx, hp, hq), A.logp(d, vocab, idx, ap, aq)
            out.append(f"{A.alfa(lh, la):.3f} (n={len(d)})")
        print(s, "  ".join(out))


if __name__ == "__main__":
    main()
