"""Spark écrit les lots et les relit en streaming. Python simule leur arrivée."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from moteur import variables


def rejouer(spark, historique, modele):
    nom = "flux_" + uuid4().hex
    with TemporaryDirectory() as tmp:
        stockage = Path(tmp) / "lots"
        entree = Path(tmp) / "entree"
        entree.mkdir()
        novembre = historique.where("jour >= DATE '2026-11-01'")
        (novembre.withColumnRenamed("jour","date_source")
         .selectExpr("*", "date_source AS lot").coalesce(1)
         .write.partitionBy("lot").parquet(str(stockage)))
        flux = (spark.readStream.schema(historique.withColumnRenamed("jour","date_source").schema)
                .parquet(str(entree)).withColumnRenamed("date_source","jour"))
        query = flux.writeStream.format("memory").queryName(nom).outputMode("append").start()
        try:
            veille = historique.where("jour=DATE '2026-10-31'")
            for fichier in sorted(stockage.glob("lot=*/*.parquet")):
                fichier.rename(entree / (fichier.parent.name + ".parquet"))
                query.processAllAvailable()
                # La fenêtre ne voit que le 31 octobre et les jours déjà reçus.
                recus = spark.table(nom)
                entrees = variables(veille.unionByName(recus))
                dernier = entrees.where("jour = DATE '" + fichier.parent.name[4:] + "'")
                lignes = modele.transform(dernier).selectExpr("jour","barrage","demain","prediction",
                    "sum(reserve) over(partition by jour) AS reserve_mm3",
                    "100*sum(reserve) over(partition by jour)/sum(capacite) over(partition by jour) AS taux_global",
                    "count(*) over(partition by jour) AS barrages").orderBy("prediction").collect()
                if len(lignes) != 5:
                    raise ValueError("Lot incomplet")
                yield lignes
        finally:
            query.stop()
            spark.catalog.dropTempView(nom)
