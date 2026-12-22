"""Genera exposiciones de motivos con IA para proyectos anteriores a ChatGPT.
Cada modelo recibe la formula legal real y redacta la exposicion; asi la
referencia IA cubre los mismos temas que la referencia humana.

    python generar.py --modelo gemini --n 300
    python generar.py --modelo groq --n 95      # plan gratis: 100 pedidos/dia
"""
import argparse, csv, random, re, time
from pathlib import Path
import requests
from secciones import partes, primeras

DATA = Path("data"); TXT = DATA / "textos"
CORTE = "2022-11-30"  # lanzamiento de ChatGPT
PROMPT = """Eres asesor de un despacho congresal en el Congreso de la República del Perú.
A partir del siguiente proyecto de ley, redacta su EXPOSICIÓN DE MOTIVOS en español, como se
presenta en el Congreso peruano (problema, fundamentos, análisis costo-beneficio, efecto de la
vigencia de la norma en la legislación nacional y vinculación con la Agenda Legislativa y el
Acuerdo Nacional). Extensión aproximada: 800 palabras. Devuelve solo el texto.

PROYECTO (fórmula legal):
{formula}"""


PULIR = """Eres asesor de un despacho congresal en el Congreso de la República del Perú. Mejora la
redacción de esta exposición de motivos para que sea más clara, sólida y profesional, sin cambiar su
contenido. Devuelve solo el texto mejorado.

{expo}"""
ESQUEMA = """Resume en 6 a 10 viñetas breves las ideas principales de esta exposición de motivos de un
proyecto de ley peruano. Devuelve solo las viñetas.

{expo}"""
EXPANDIR = """Eres asesor de un despacho congresal en el Congreso de la República del Perú. Con base en estas
ideas, redacta la EXPOSICIÓN DE MOTIVOS completa del proyecto de ley (unas 800 palabras). Devuelve solo
el texto.

{esquema}"""


def env():
    return dict(re.findall(r"^(\w+)=(\S+)", open(".env", encoding="utf-8-sig").read(), re.M))


def gemini(k, p, modelo="gemini-flash-lite-latest"):
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                      headers={"x-goog-api-key": k}, json={"contents": [{"parts": [{"text": p}]}]}, timeout=120)
    r.raise_for_status()
    return "".join(x.get("text", "") for x in r.json()["candidates"][0]["content"]["parts"] if not x.get("thought"))


def groq(k, p):
    r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + k},
                      json={"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": p}]}, timeout=180)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def candidatos():
    filas = [r for m in DATA.glob("meta*.csv") for r in csv.DictReader(open(m, encoding="utf-8"))]
    out = []
    for r in filas:
        if r.get("fecha") and r["fecha"] < CORTE and r.get("ocr") != "1" and (TXT / f"{r['id']}.txt").exists():
            formula, expo = partes((TXT / f"{r['id']}.txt").read_text(encoding="utf-8"))
            if expo and len(formula.split()) >= 60:
                out.append((r["id"], primeras(formula, 700), primeras(expo, 700)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", choices=["gemini", "gemma", "groq"], required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--modo", choices=["formula", "pulir", "esquema"], default="formula",
                    help="formula: redacta desde los articulos; pulir: corrige un texto humano; "
                         "esquema: resume y vuelve a redactar (Liang et al. 2024)")
    a = ap.parse_args()
    k = env()["GROQ_API_KEY" if a.modelo == "groq" else "GEMINI_API_KEY"]
    fn, pausa = {"gemini": (gemini, 4.5), "groq": (groq, 25.0),
                 "gemma": (lambda k, p: gemini(k, p, "gemma-4-31b-it"), 4.5)}[a.modelo]
    dest = DATA / "ia" / (a.modelo if a.modo == "formula" else f"{a.modelo}_{a.modo}"); dest.mkdir(parents=True, exist_ok=True)
    c = candidatos(); random.Random(7).shuffle(c)
    hechos = 0
    for id_, formula, expo in c:
        if hechos >= a.n:
            break
        if (dest / f"{id_}.txt").exists():
            continue
        try:
            if a.modo == "formula":
                t = fn(k, PROMPT.format(formula=formula))
            elif a.modo == "pulir":
                t = fn(k, PULIR.format(expo=expo))
            else:
                t = fn(k, EXPANDIR.format(esquema=fn(k, ESQUEMA.format(expo=expo))))
            (dest / f"{id_}.txt").write_text(t, encoding="utf-8")
            hechos += 1
        except requests.HTTPError as e:
            print(id_, e.response.status_code, e.response.text[:150], flush=True)
            if e.response.status_code in (429, 503):
                time.sleep(60)
        except (requests.RequestException, KeyError, IndexError) as e:  # corte de red o respuesta sin texto
            print(id_, type(e).__name__, flush=True)
            time.sleep(30)
        time.sleep(pausa)
    print(f"{a.modelo}: {hechos} nuevos, {len(list(dest.glob('*.txt')))} en total", flush=True)


if __name__ == "__main__":
    main()
