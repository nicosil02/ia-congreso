"""OCR de los PDFs escaneados del periodo 2016-2021 (data/escaneados) con PaddleOCR,
misma configuracion que Base_legislativa/votaciones/ocr_pleno.py. Escribe el texto en
data/textos y una fila en data/meta_ocr.csv (marca ocr=1 para controlarlo en el analisis).

    python ocr.py
"""
import csv, io, sys
from pathlib import Path
import pymupdf as fitz
import numpy as np
from PIL import Image

sys.path.insert(0, r"C:\Users\Usuario\Documents\GitHub\Base_legislativa")
from votaciones.ocr_pleno import _ocr  # noqa: E402
import recolectar as R  # noqa: E402
from secciones import partes  # noqa: E402

DATA = Path("data"); ESC = DATA / "escaneados"; TXT = DATA / "textos"
PAGINAS = 12  # ponytail: la exposicion suele empezar antes de la pag. 6; subir si quedan cortas


def texto_pdf(ocr, ruta, dpi=120):
    """OCR pagina a pagina; se detiene cuando ya hay 700 palabras despues de
    'EXPOSICION DE MOTIVOS' (lo unico que usa el analisis)."""
    lineas = []
    with fitz.open(ruta) as doc:
        for page in list(doc)[:PAGINAS]:
            pix = page.get_pixmap(dpi=dpi)
            img = np.array(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
            r = ocr.predict(img)[0]
            items = sorted(zip(r["rec_texts"], r["rec_boxes"].tolist()), key=lambda x: (x[1][1] // 15, x[1][0]))
            lineas += [t for t, _ in items] + [""]
            _, expo = partes("\n".join(lineas))
            if len(expo.split()) >= 700:
                break
    return "\n".join(lineas)


def main():
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--parte", type=int, default=0); ap.add_argument("--partes", type=int, default=1)
    a = ap.parse_args()
    cache = DATA / "lista_2016.csv"
    if not cache.exists():
        filas = R.lista_2016()
        csv.writer(open(cache, "w", newline="", encoding="utf-8")).writerows([(f["pley_num"], f["fecha"]) for f in filas])
    fechas = {("2016", n): f for n, f in csv.reader(open(cache, encoding="utf-8"))}
    import sqlite3
    db = sqlite3.connect(r"C:\Users\Usuario\Documents\GitHub\Base_legislativa\proyectos.db")
    autores = {}
    for per, n, f, au in db.execute("SELECT per_par_id, pley_num, substr(fec_presentacion,1,10), autores_raw FROM proyectos"):
        fechas[(str(per), str(n))] = f; autores[(str(per), str(n))] = au or ""
    META = DATA / f"meta_ocr{a.parte}.csv"
    hechos = {r.get("id") for m in DATA.glob("meta_ocr*.csv") for r in csv.DictReader(open(m, encoding="utf-8"))}
    nuevo = not META.exists()
    out = open(META, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(out, R.CAMPOS + ["ocr"])
    if nuevo:
        w.writeheader()
    ocr = _ocr()
    import time
    vistos = set(hechos)
    while True:
        pdfs = sorted(p for p in ESC.glob("*.pdf") if p.stem not in vistos and int(p.stem.split("_")[1]) % a.partes == a.parte)
        if not pdfs:
            if not any(DATA.glob("descargando.flag")):
                break
            time.sleep(60); continue
        vistos |= {p.stem for p in pdfs}
        procesar(ocr, pdfs, w, out, fechas, autores)
    print("listo", flush=True)


def procesar(ocr, pdfs, w, out, fechas, autores):
    for i, p in enumerate(pdfs, 1):
        try:
            t = texto_pdf(ocr, p)
        except Exception as e:
            print(p.stem, type(e).__name__, str(e)[:120], flush=True); continue
        per, n = p.stem.split("_")
        f = fechas.get((per, n), "")
        if len(t.split()) > 200 and f:
            (TXT / f"{p.stem}.txt").write_text(t, encoding="utf-8")
            w.writerow({"id": p.stem, "periodo": per, "pley_num": n, "fecha": f,
                        "semestre": R.semestre(f), "autores": autores.get((per, n), ""), "url": "",
                        "palabras": len(t.split()), "ocr": 1})
            out.flush()
        if i % 25 == 0:
            print(f"{i}/{len(pdfs)}", flush=True)


if __name__ == "__main__":
    main()
