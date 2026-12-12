"""Extraction des quatre formats Excel du Tensift en un seul tableau."""
from pathlib import Path
from datetime import date
import json
from urllib.request import urlopen

import openpyxl
import pandas as pd

def collecter():
    dossier = Path("data/raw")
    dossier.mkdir(parents=True, exist_ok=True)
    liens = json.loads(Path("sources.json").read_text())
    lignes = []
    for mois, nom in enumerate(["aout", "sept", "oct", "nov"], 8):
        url = liens[nom]
        fichier = dossier / url.split("/")[-1]
        if not fichier.exists():
            with urlopen(url, timeout=90) as reponse:
                fichier.write_bytes(reponse.read())
        livre = openpyxl.load_workbook(fichier, data_only=True, read_only=True)
        table = list(livre.active.values)
        livre.close()
        # Le tableau est décalé en novembre et les en-têtes varient en octobre.
        i, j = next((i,j) for i,r in enumerate(table) for j,v in enumerate(r)
                    if str(v).strip() == "JOUR")
        noms = next(r for r in table if "Yacoub" in str(r))
        for r in table[i+1:]:
            jour = date(2026, mois, int(r[j]))
            for k in range(j+1, j+11, 2):
                lignes.append([jour, noms[k].strip(), table[i-1][k], r[k], r[k+1]])
    df = pd.DataFrame(lignes, columns=["jour","barrage","capacite","reserve","taux"])
    assert len(df) == 610 and not df.duplicated(["jour","barrage"]).any()
    for col in ["reserve","taux"]:
        df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", "."),errors="coerce")
    print(df.describe(include="all").T)
    print("Écarts supérieurs à 0,1 point :", ((100*df.reserve/df.capacite-df.taux).abs()>0.1).sum())
    df.to_csv("data/tensift.csv",index=False)

if __name__ == "__main__":
    collecter()
