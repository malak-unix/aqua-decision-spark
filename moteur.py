import os
import sys
from pyspark.sql import SparkSession
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegression

SCHEMA = "jour date, barrage string, capacite double, reserve double, taux double"

def session():
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ.setdefault("SPARK_LOCAL_IP","127.0.0.1")
    return (SparkSession.builder.master("local[2]").appName("AquaDecision")
            .config("spark.sql.shuffle.partitions","2").getOrCreate())

def analyser(spark):
    brut = spark.read.schema(SCHEMA).option("header",True).csv("data/tensift.csv")
    brut.createOrReplaceTempView("mesures")
    # Recalcul uniforme pour éviter les différences d'arrondi et de format.
    propre = spark.sql("""
        SELECT DISTINCT jour, trim(barrage) AS barrage, capacite, reserve,
               100 * reserve / capacite AS taux
        FROM mesures WHERE capacite > 0 AND reserve BETWEEN 0 AND capacite
    """)
    propre.createOrReplaceTempView("propre")
    serie = spark.sql("""
        SELECT *, taux - lag(taux) OVER w AS variation,
               lead(taux) OVER w AS cible, lead(jour) OVER w AS demain,
               lag(jour) OVER w AS hier
        FROM propre WINDOW w AS (PARTITION BY barrage ORDER BY jour)
    """).where("datediff(jour,hier)=1")
    vecteur = VectorAssembler(inputCols=["taux","variation","capacite"],outputCol="features")
    donnees = vecteur.transform(serie)
    # La séparation porte sur le jour prédit et garde novembre pour le test.
    paires = donnees.where("datediff(demain,jour)=1")
    train = paires.where("demain < DATE '2026-11-01'")
    modele = LinearRegression(labelCol="cible",regParam=0.01).fit(train)
    resultats = modele.transform(donnees).select("jour","barrage","taux","variation","demain","cible","prediction")
    resultats.createOrReplaceTempView("previsions")
    scores = spark.sql("""
        SELECT count(*) AS n, avg(abs(cible-prediction)) AS mae_ml,
               avg(abs(cible-taux)) AS mae_reference,
               sqrt(avg(pow(cible-prediction,2))) AS rmse_ml
        FROM previsions WHERE demain >= DATE '2026-11-01' AND datediff(demain,jour)=1
    """).first().asDict()
    return propre.orderBy("jour","barrage").toPandas(), resultats.toPandas(), scores

if __name__ == "__main__":
    spark = session()
    historique, predictions, scores = analyser(spark)
    print(len(historique), scores)
    spark.stop()
