"""Redes verificadas por la comunidad de Wikidata, solo para candidatas con artículo propio en Wikipedia."""
import json
import urllib.parse

from . import red

CONSULTA = """SELECT ?t ?ig ?tt ?yt ?x ?img ?alto WHERE {
 VALUES ?t { %s } ?a schema:name ?t; schema:isPartOf <https://en.wikipedia.org/>; schema:about ?p. ?p wdt:P31 wd:Q5.
 OPTIONAL{?p wdt:P2003 ?ig} OPTIONAL{?p wdt:P7085 ?tt} OPTIONAL{?p wdt:P2397 ?yt} OPTIONAL{?p wdt:P2002 ?x} OPTIONAL{?p wdt:P18 ?img} OPTIONAL{?p wdt:P2048 ?alto} }"""


def redes(titulos):
    """{título: {'instagram','tiktok','youtube','x','foto','alto'}}"""
    out = {}
    titulos = sorted(set(titulos))
    for i in range(0, len(titulos), 80):
        vals = " ".join(json.dumps(t, ensure_ascii=False) + "@en" for t in titulos[i:i + 80])
        d = red.obj("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(CONSULTA % vals), timeout=60)
        for b in d["results"]["bindings"]:
            v = {k: x["value"] for k, x in b.items()}
            r = out.setdefault(v["t"], {})
            for de, a in (("ig", "instagram"), ("tt", "tiktok"), ("yt", "youtube"), ("x", "x"), ("img", "foto")):
                if v.get(de):
                    r.setdefault(a, v[de])
            if v.get("alto"):
                cm = float(v["alto"])
                cm = cm * 100 if cm < 3 else cm
                if 140 < cm < 210:
                    r.setdefault("alto", str(round(cm)))
    return out
