"""Rejouer novembre, un fichier par journée, dans une session locale."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from moteur import SCHEMA

def rejouer(spark, historique):
    nom = "flux_" + uuid4().hex
    with TemporaryDirectory() as tmp:
        dossier = Path(tmp)
        source = spark.readStream.schema(SCHEMA).option("header",True).csv(str(dossier))
        query = (source.writeStream.format("memory").queryName(nom)
                 .outputMode("append").start())
        try:
            novembre = historique[historique.jour.astype(str) >= "2026-11-01"]
            for jour, lot in novembre.groupby("jour"):
                fichier = dossier / ("_" + str(jour) + ".tmp")
                lot.to_csv(fichier,index=False)
                fichier.rename(dossier / (str(jour)+".csv"))
                query.processAllAvailable()
                yield spark.sql(f"""
                    SELECT jour, count(*) AS barrages, sum(reserve) AS reserve_mm3,
                           100 * sum(reserve)/sum(capacite) AS taux_global
                    FROM {nom} GROUP BY jour ORDER BY jour
                """).toPandas()
        finally:
            query.stop()
            spark.catalog.dropTempView(nom)
