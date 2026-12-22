"""Descarga en GitHub Actions lo que falta (proyectos sin texto en listas/hechos.txt).
PDF digital -> pdftotext; escaneo -> tesseract pagina a pagina hasta tener la exposicion
de motivos. Guarda out/textos/<id>.txt.gz y out/meta_<shard>.csv.

    python ci.py <shard> <n_shards> <minutos>
"""
import csv, gzip, subprocess, sys, tempfile, time, zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import recolectar as R
from secciones import partes

OUT = Path("out"); TXT = OUT / "textos"
PAGINAS = 12


def ocr(pdf):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.pdf"; f.write_bytes(pdf)
        info = subprocess.run(["pdfinfo", str(f)], capture_output=True, text=True).stdout
        n = int(next((l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")), "1"))
        texto = []
        for p in range(1, min(n, PAGINAS) + 1):
            subprocess.run(["pdftoppm", "-r", "150", "-gray", "-png", "-f", str(p), "-l", str(p), str(f), f"{d}/p"],
                           capture_output=True)
            img = next(Path(d).glob("p*.png"), None)
            if img is None:
                continue
            texto.append(subprocess.run(["tesseract", str(img), "-", "-l", "spa"], capture_output=True,
                                        text=True).stdout)
            img.unlink()
            if len(partes("\n".join(texto))[1].split()) >= 700:
                break
        return "\n".join(texto)


ES_OCR = {}


def texto_u_ocr(f, pdf):
    t = R.pdf_a_texto(pdf) or ""
    if len(t.split()) > 200:
        return t
    ES_OCR[f"{f['periodo']}_{f['pley_num']}"] = True
    return ocr(pdf)


R.texto_o_guardar = texto_u_ocr  # bajar_2016/bajar_2021 lo llaman al tener el PDF


def main():
    shard, n, minutos = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
    fin = time.time() + minutos * 60
    TXT.mkdir(parents=True, exist_ok=True)
    hechos = set(Path("listas/hechos.txt").read_text().split()) | {p.name[:-7] for p in TXT.glob("*.txt.gz")}
    filas = [{"periodo": int(r["periodo"]), "pley_num": r["pley_num"], "fecha": r["fecha"], "archivo": r["archivo"],
              "autores": r["autores"]} for r in csv.DictReader(open("listas/lista_2021.csv", encoding="utf-8"))]
    filas += [{"periodo": 2016, "pley_num": n_, "fecha": f} for n_, f in csv.reader(open("listas/lista_2016.csv", encoding="utf-8"))]
    pend = [f for f in filas if f"{f['periodo']}_{f['pley_num']}" not in hechos
            and zlib.crc32(f"{f['periodo']}_{f['pley_num']}".encode()) % n == shard]
    print(f"shard {shard}: {len(pend)} pendientes", flush=True)
    meta = OUT / f"meta_{shard}.csv"
    nuevo = not meta.exists()
    w = csv.DictWriter(open(meta, "a", newline="", encoding="utf-8"), R.CAMPOS + ["ocr"])
    if nuevo:
        w.writeheader()

    def tarea(f):
        if time.time() > fin:
            return f, None, ""
        try:
            return (f, *(R.bajar_2016 if f["periodo"] == 2016 else R.bajar_2021)(f))
        except Exception as e:
            print("error", f["pley_num"], type(e).__name__, flush=True)
            return f, None, ""

    hechos_n = 0
    with ThreadPoolExecutor(3) as ex:
        for i, fu in enumerate(as_completed([ex.submit(tarea, f) for f in pend]), 1):
            f, texto, url = fu.result()
            id_ = f"{f['periodo']}_{f['pley_num']}"
            if texto and len(texto.split()) > 200:
                with gzip.open(TXT / f"{id_}.txt.gz", "wt", encoding="utf-8") as g:
                    g.write(" ".join(texto.split(" ")[:8000]))
                w.writerow({"id": id_, "periodo": f["periodo"], "pley_num": f["pley_num"], "fecha": f["fecha"],
                            "semestre": R.semestre(f["fecha"]), "autores": f.get("autores", ""), "url": url,
                            "palabras": len(texto.split()), "ocr": int(ES_OCR.get(id_, False))})
                hechos_n += 1
            if i % 100 == 0:
                print(f"{i}/{len(pend)} con texto {hechos_n}", flush=True)
    print(f"listo: {hechos_n} nuevos", flush=True)


if __name__ == "__main__":
    main()
