"""Palabras en exceso (Kobak et al. 2025): frecuencia (share de documentos que la usan)
en 2025-2026 frente al maximo observado en 2018-2023, antes de que la IA se note.

    python excedentes.py
"""
import csv
from collections import Counter
from pathlib import Path
from analizar import humanos

def main():
    hum = humanos()
    base = [h["bolsa"] for h in hum if "2018" <= h["fecha"][:4] <= "2023"]
    por_anio = {}
    for h in hum:
        if "2018" <= h["fecha"][:4] <= "2023":
            por_anio.setdefault(h["fecha"][:4], []).append(h["bolsa"])
    post = [h["bolsa"] for h in hum if h["fecha"] >= "2025-07-01" and h["periodo"] in ("2021", "2026")]
    ia = [__import__("analizar").bolsa(p.read_text(encoding="utf-8")) for p in Path("data/ia").glob("*/*.txt")]
    f = lambda docs: (lambda c: {w: c[w] / len(docs) for w in c})(Counter(w for d in docs for w in d))
    fb = {a: f(d) for a, d in por_anio.items()}
    fp, fi = f(post), f(ia)
    filas = []
    for w, p in fp.items():
        maxb = max(fb[a].get(w, 0) for a in fb)
        if p >= 0.05 and p - maxb >= 0.03:
            filas.append((w, round(maxb, 3), round(p, 3), round(p - maxb, 3), round(fi.get(w, 0), 3)))
    filas.sort(key=lambda x: -x[3])
    csv.writer(open("data/excedentes.csv", "w", newline="", encoding="utf-8")).writerows(
        [("palabra", "max_2018_2023", "2025S2_2026", "exceso", "en_textos_IA")] + filas)
    print(f"docs base {len(base)} | post {len(post)} | IA {len(ia)}")
    print("palabra            antes  ahora  exceso  IA")
    for r in filas[:40]:
        print(f"{r[0]:<18} {r[1]:.2f}   {r[2]:.2f}   +{r[3]:.2f}   {r[4]:.2f}")

if __name__ == "__main__":
    main()
