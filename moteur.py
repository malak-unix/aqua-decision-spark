import os
import sys
from pyspark.sql import SparkSession
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegression


from collecte import connecteur, PARQUET

def session(excel=False):
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ.setdefault("SPARK_LOCAL_IP","127.0.0.1")
    builder = (SparkSession.builder.master("local[2]").appName("AquaDecision")
            .config("spark.sql.shuffle.partitions","2"))

    if excel:
        builder = builder.config("spark.jars",connecteur())
    return builder.getOrCreate()


def variables(df):
    # Les décalages sont calculés séparément pour chaque barrage.
    serie = df.selectExpr("*",
        "taux - lag(taux) OVER (PARTITION BY barrage ORDER BY jour) AS variation",
        "lag(jour) OVER (PARTITION BY barrage ORDER BY jour) AS hier",
        "lead(taux) OVER (PARTITION BY barrage ORDER BY jour) AS cible",
        "date_add(jour,1) AS demain").where("datediff(jour,hier)=1")
    vecteur = VectorAssembler(inputCols=["taux","variation","capacite"],outputCol="features")
    return vecteur.transform(serie)


def analyser(spark):
    df = spark.read.parquet(PARQUET).cache()
    donnees = variables(df)
    train = donnees.where("demain < DATE '2026-11-01' AND cible IS NOT NULL")
    modele = LinearRegression(labelCol="cible",regParam=0.01).fit(train)
    pred = modele.transform(donnees).select("jour","barrage","taux","demain","cible","prediction").cache()
    test = pred.where("demain >= DATE '2026-11-01' AND cible IS NOT NULL")
    scores = test.selectExpr("count(*) AS n", "avg(abs(cible-prediction)) AS mae_ml",
        "avg(abs(cible-taux)) AS mae_reference",
        "sqrt(avg(pow(cible-prediction,2))) AS rmse_ml",
        "100*(1-avg(abs(cible-prediction))/avg(abs(cible-taux))) AS gain").first().asDict()
    return df, pred, scores, modele


if __name__ == "__main__":
    spark = session()
    historique, predictions, scores, modele = analyser(spark)
    print(historique.count(), scores)
    spark.stop()
