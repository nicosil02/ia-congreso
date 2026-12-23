"""Figura 1: % estimado de exposiciones de motivos con redaccion o correccion con IA, por semestre."""
import csv, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = sys.argv[1] if len(sys.argv) > 1 else "data/alfa_semestre.csv"
out = sys.argv[2] if len(sys.argv) > 2 else "../ensayo-flacso-ia/figuras/fig1_ia_semestre"
r = [x for x in csv.DictReader(open(src, encoding="utf-8"))]
s = [x["semestre"] for x in r]
a, lo, hi = ([100 * float(x[k]) for x in r] for k in ("alfa", "ic_bajo", "ic_alto"))
x = range(len(s))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, ax = plt.subplots(figsize=(6.5, 3.4))
for i in x:
    nuevo = s[i] == "2026-S2"
    ax.errorbar(i, a[i], yerr=[[a[i] - lo[i]], [hi[i] - a[i]]], fmt="o", ms=5, capsize=2, lw=1,
                color="#1f4e79", mfc="white" if nuevo else "#1f4e79")
ax.plot(list(x), a, color="#1f4e79", lw=0.8, alpha=.5)
k = s.index("2022-S2") + 0.5 if "2022-S2" in s else None
if k:
    ax.axvline(k, color="#999", ls="--", lw=0.8)
    ax.text(k + 0.1, max(hi) * 0.95, "ChatGPT\n(nov. 2022)", fontsize=8, color="#555", va="top")
ax.set_xticks(list(x)); ax.set_xticklabels(s, rotation=45, ha="right")
ax.set_ylabel("Exposiciones de motivos con IA (%)")
ax.set_ylim(0, max(hi) * 1.08)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(f"{out}.{ext}", dpi=300)
print("ok")
