"""Descarga una muestra estratificada por semestre de proyectos de ley del
Congreso peruano (2016-2021 y 2021-2026+) y guarda el texto de cada PDF.

    python recolectar.py --por-semestre 150

Fuentes publicas. Pausa entre pedidos para no cargar los portales.
Salida: data/meta.csv (una fila por proyecto) y data/textos/<id>.txt
"""
import argparse, base64, csv, html, random, re, sqlite3, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests

UA = {"User-Agent": "Mozilla/5.0 (investigacion academica)"}
OLD = "https://www2.congreso.gob.pe"
VIEW = OLD + "/Sicr/TraDocEstProc/CLProLey2016.nsf/Local%20Por%20Numero?OpenView&Start={s}&Count=500"
EXPV = OLD + "/sicr/tradocestproc/Expvirt_2011.nsf/visbusqptramdoc1621/{n}?opendocument"
API = "https://api.congreso.gob.pe/spley-portal-service/archivo/{e}/pdf"
BASE_DB = Path(r"C:\Users\Usuario\Documents\GitHub\Base_legislativa\proyectos.db")
DATA = Path("data"); TXT = DATA / "textos"; ESC = DATA / "escaneados"
CAMPOS = ["id", "periodo", "pley_num", "fecha", "semestre", "autores", "url", "palabras"]
PAUSA = 1.0


def semestre(fecha):  # 'YYYY-MM-DD'
    return f"{fecha[:4]}-{'S1' if int(fecha[5:7]) <= 6 else 'S2'}"


def get(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=90, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(3 * (i + 1))
    return None


def pdf_a_texto(contenido):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
        fh.write(contenido)
    p = subprocess.run(["pdftotext", "-enc", "UTF-8", fh.name, "-"], capture_output=True)
    Path(fh.name).unlink(missing_ok=True)
    return p.stdout.decode("utf-8", "replace")


def lista_2016():
    filas, s = [], 1
    while True:
        r = get(VIEW.format(s=s))
        t = r.content.decode("latin-1") if r else ""
        nuevas = 0
        for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", x))).strip()
                 for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)]
            if len(c) >= 3 and re.fullmatch(r"\d{5}", c[0]) and re.fullmatch(r"\d\d/\d\d/\d{4}", c[2]):
                m, d, y = c[2].split("/")
                filas.append({"periodo": 2016, "pley_num": c[0], "fecha": f"{y}-{m}-{d}"})
                nuevas += 1
        if nuevas == 0:
            return filas
        s += 500
        time.sleep(PAUSA)


def lista_2021():
    con = sqlite3.connect(BASE_DB)
    # El primer archivo subido de cada expediente es el texto del proyecto.
    q = """SELECT p.per_par_id, p.pley_num, substr(p.fec_presentacion,1,10), MIN(a.proyecto_archivo_id), p.autores_raw
           FROM proyectos p JOIN archivos a ON p.per_par_id=a.per_par_id AND p.pley_num=a.pley_num
           AND p.cod_tipo_parl=a.cod_tipo_parl
           WHERE p.fec_presentacion >= '2021-07-26' GROUP BY p.per_par_id, p.cod_tipo_parl, p.pley_num"""
    return [{"periodo": per, "pley_num": str(n), "fecha": f, "archivo": aid, "autores": au or ""}
            for per, n, f, aid, au in con.execute(q)]


DOCS = "https://www.leyes.congreso.gob.pe/Documentos/2016_2021/Proyectos_de_Ley_y_de_Resoluciones_Legislativas/"


def pdf_con_respaldo(url):
    """PDF desde el portal; si el portal esta caido (503), copia del Wayback Machine."""
    try:
        p = requests.get(url, headers=UA, timeout=90)
        if p.status_code == 200 and p.content[:4] == b"%PDF":
            return p
        if p.status_code != 503:
            return None
        w = requests.get("https://web.archive.org/web/2024id_/" + url, headers=UA, timeout=90)
        if w.status_code == 200 and w.content[:4] == b"%PDF":
            return w
    except requests.RequestException:
        pass
    return None


def texto_o_guardar(f, pdf):
    """Texto del PDF; si es escaneo (sin capa de texto) guarda el PDF para OCR."""
    t = pdf_a_texto(pdf)
    if len((t or "").split()) <= 200:
        ESC.mkdir(exist_ok=True)
        (ESC / f"{f['periodo']}_{f['pley_num']}.pdf").write_bytes(pdf)
    return t


def bajar_2016(f):
    # El expediente virtual tarda ~20 s por consulta; el nombre del PDF casi
    # siempre es PL<num><fecha>, asi que se adivina primero y se consulta solo si falla.
    n, d = f["pley_num"], f["fecha"].replace("-", "")
    for nombre in (f"PL{n}{d}.pdf", f"PL{n}{d}..pdf", f"PL{n}{d}..PDF", f"PL{n}_{d}.pdf", f"PL{n}-{d}.pdf", f"PL{n}{d}.PDF"):
        p = pdf_con_respaldo(DOCS + nombre)
        if p is not None:
            return texto_o_guardar(f, p.content), DOCS + nombre
    r = get(EXPV.format(n=n))
    if not r:
        return None, ""
    links = [l for l in re.findall(r'href="([^"]+\.pdf)"', r.content.decode("latin-1"), re.I)
             if "Proyectos_de_Ley_y_de_Resoluciones_Legislativas/PL" + n in l]
    if not links:
        return None, ""
    url = links[0].replace("http://", "https://")
    p = pdf_con_respaldo(url)
    return (texto_o_guardar(f, p.content) if p is not None else None), url


def bajar_2021(f):
    e = base64.b64encode(str(f["archivo"]).encode()).decode().rstrip("=")
    url = API.format(e=e)
    p = pdf_con_respaldo(url)
    return (texto_o_guardar(f, p.content) if p is not None else None), url


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--por-semestre", type=int, default=150)
    ap.add_argument("--semilla", type=int, default=2027)
    ap.add_argument("--grupo", choices=["antiguo", "nuevo"], required=True,
                    help="antiguo = portal 2016-2021 (lento), nuevo = API 2021+ (rapido); corren en procesos separados")
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True); TXT.mkdir(exist_ok=True)
    meta = DATA / f"meta_{a.grupo}.csv"
    hechos = {r.get("id") for m in DATA.glob("meta*.csv") for r in csv.DictReader(open(m, encoding="utf-8"))}
    sin_texto = DATA / "sin_texto.txt"  # PDFs escaneados o inexistentes: no reintentar
    hechos |= set(sin_texto.read_text().split()) if sin_texto.exists() else set()
    st = open(sin_texto, "a")
    filas = lista_2016() if a.grupo == "antiguo" else lista_2021()
    print(f"universo: {len(filas)} proyectos", flush=True)
    rnd = random.Random(a.semilla)
    por_sem = {}
    filas = list({(f["periodo"], f["pley_num"]): f for f in filas}.values())
    for f in filas:
        por_sem.setdefault((f["periodo"], semestre(f["fecha"])), []).append(f)
    muestra = []
    for k in sorted(por_sem):
        g = por_sem[k]; rnd.shuffle(g); muestra += g[:a.por_semestre]
    vistos, pendientes = set(hechos), []
    for f in muestra:
        k = f"{f['periodo']}_{f['pley_num']}"
        if k not in vistos:
            vistos.add(k); pendientes.append(f)
    rnd.shuffle(pendientes)  # intercala ambos servidores
    print(f"pendientes: {len(pendientes)}", flush=True)
    nuevo = not meta.exists()
    out = open(meta, "a", newline="", encoding="utf-8"); w = csv.DictWriter(out, CAMPOS)
    if nuevo:
        w.writeheader()

    def tarea(f):
        try:
            texto, url = (bajar_2016 if f["periodo"] == 2016 else bajar_2021)(f)
        except Exception as e:  # un PDF roto o cortado no debe tumbar la corrida
            print(f"error {f['pley_num']}: {type(e).__name__}", flush=True)
            texto, url = None, ""
        time.sleep(PAUSA)
        return f, texto, url

    with ThreadPoolExecutor(max_workers=a.hilos) as ex:
        futs = [ex.submit(tarea, f) for f in pendientes]
        for i, fu in enumerate(as_completed(futs), 1):
            f, texto, url = fu.result()
            id_ = f"{f['periodo']}_{f['pley_num']}"
            if texto and len(texto.split()) > 200:
                (TXT / f"{id_}.txt").write_text(texto, encoding="utf-8")
                w.writerow({"id": id_, "periodo": f["periodo"], "pley_num": f["pley_num"], "fecha": f["fecha"],
                            "semestre": semestre(f["fecha"]), "autores": f.get("autores", ""), "url": url,
                            "palabras": len(texto.split())})
                out.flush()
            elif texto is not None:
                st.write(id_ + "\n"); st.flush()
            if i % 100 == 0:
                print(f"{i}/{len(pendientes)}", flush=True)
    print("listo", flush=True)


if __name__ == "__main__":
    main()
