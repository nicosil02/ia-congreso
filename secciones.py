"""Separa la formula legal y la exposicion de motivos de cada proyecto."""
import re

EXPO = re.compile(r"EXPOSICI[ÓO]N\s+DE\s+MOTIVOS", re.I)
FORM = re.compile(r"F[ÓO]RMULA\s+LEGAL|TEXTO\s+NORMATIVO", re.I)


# Lema oficial del anio en el membrete ("Año de la recuperación y consolidación de la economía
# peruana", "Decenio de la Igualdad..."): cambia cada anio y no es estilo del redactor.
LEMA = re.compile(r"^\W{0,3}(a[ñn]o|decenio)\s+(de|del)\b[^\n]{0,160}$", re.I | re.M)


def limpiar(t):
    t = LEMA.sub("", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def partes(texto):
    """(formula, exposicion). Exposicion vacia si el PDF no la trae."""
    m = EXPO.search(texto)
    if not m:
        return limpiar(texto), ""
    f = FORM.search(texto, 0, m.start())
    formula = texto[f.start():m.start()] if f else texto[:m.start()]
    return limpiar(formula), limpiar(texto[m.end():])


def primeras(t, n):
    return " ".join(t.split()[:n])
