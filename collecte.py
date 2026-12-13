"""Le client HTTP copie les fichiers tels quels. Spark lit et transforme leur contenu."""
from pathlib import Path
import hashlib
import json
from urllib.request import urlopen
from shutil import copyfileobj
from pyspark.sql import functions as F

VERSION = "4.0.1_0.32.3-prerelease17"
JAR = Path(".cache/excel.jar")
URL = (f"https://repo.maven.apache.org/maven2/dev/mauch/spark-excel_2.13/"
       f"{VERSION}/spark-excel_2.13-{VERSION}.jar")
SHA = "fc5f851bc165e9964f2f72d40c6377c62e3b625fd125a4d50a369a72081d8b47"
DOSSIER = Path("data/raw")
PARQUET = "data/tensift_spark"


def copier(url, fichier):
    if fichier.exists():
        return
    fichier.parent.mkdir(parents=True, exist_ok=True)
    temporaire = fichier.with_suffix(".part")
    with urlopen(url, timeout=120) as source, temporaire.open("wb") as sortie:
        copyfileobj(source, sortie)
    temporaire.replace(fichier)


def connecteur():
    copier(URL, JAR)
    if hashlib.sha256(JAR.read_bytes()).hexdigest() != SHA:
        raise ValueError("Connecteur incomplet ou modifié. Vérifier .cache/excel.jar")
    return JAR.resolve().as_uri()


EMPREINTES = {'nov': '88cc089d2b5f5319e27b5cc48d2e7e87364690237a5f011b338a9b373aa4f887', 'aout': '818c761003cc96ba0bf0fd3da076089f956020ac09905de97b2dbefef54358d7', 'sept': '54195396f6358913416770b8dc2e90f1976d806186e50a96c75ca7fd6721eb46', 'oct': 'ff63f27e3b8e8b82073bdf424bf355754c694230c61d4db3b0d013e19a643c3d'}

def lire(spark):
    liens = json.loads(Path("sources.json").read_text(encoding="utf-8-sig"))
    # En novembre le rectangle de données commence en B2, les autres mois en A1.
    ensemble = None
    for mois, cle in enumerate(["aout","sept","oct","nov"], 8):
        fichier = DOSSIER / liens[cle].split("/")[-1]
        copier(liens[cle], fichier)
        if hashlib.sha256(fichier.read_bytes()).hexdigest() != EMPREINTES[cle]:
            raise ValueError(f"Classeur modifié, vérifier la source : {fichier}")
        # Deux plages pour préserver les valeurs numériques sous le format Excel.
        plages = {8:("A1:K3","A4:K34"),9:("A1:K3","A4:K33"),
                  10:("A1:K4","A5:K35"),11:("B2:L5","B6:L35")}
        entete, donnees = plages[mois]
        lecteur = spark.read.format("dev.mauch.spark.excel").option("header","false")
        noms = ["libelle","r1","t1","r2","t2","r3","t3","r4","t4","r5","t5"]
        haut = lecteur.option("dataAddress",entete).load(str(fichier)).toDF(*noms)
        schema = ", ".join(n + " DOUBLE" for n in noms)
        bas = lecteur.schema(schema).option("dataAddress",donnees).load(str(fichier))
        feuille = haut.unionByName(bas.select([F.col(c).cast("string") for c in noms]))
        feuille = feuille.withColumn("mois", F.lit(mois))
        ensemble = feuille if ensemble is None else ensemble.unionByName(feuille)
    return ensemble


def transformer(spark, feuilles):
    feuilles.createOrReplaceTempView("feuilles")
    # STACK convertit les cinq paires de colonnes en cinq lignes par jour.
    cellules = spark.sql("""
        SELECT mois, trim(libelle) AS libelle,
               stack(5,1,r1,t1,2,r2,t2,3,r3,t3,4,r4,t4,5,r5,t5)
               AS (position, valeur, pourcentage)
        FROM feuilles
    """)
    cellules.createOrReplaceTempView("cellules")
    return spark.sql("""
        WITH lignes AS (
            SELECT *, cast(try_cast(libelle AS DOUBLE) AS INT) AS numero,
              max(CASE WHEN libelle LIKE 'CAPAC%' THEN
                try_cast(replace(valeur, ',', '.') AS DOUBLE) END) OVER w AS capacite,
              max(CASE WHEN libelle NOT LIKE 'CAPAC%' AND libelle <> 'JOUR'
                       AND (cast(try_cast(libelle AS DOUBLE) AS INT) IS NULL OR cast(try_cast(libelle AS DOUBLE) AS INT)>31)
                       THEN trim(valeur) END) OVER w AS barrage
            FROM cellules WINDOW w AS (PARTITION BY mois, position)
        ), mesures AS (
            SELECT make_date(2026,mois,numero) AS jour, barrage, capacite,
                   try_cast(replace(valeur, ',', '.') AS DOUBLE) AS reserve,
                   try_cast(replace(pourcentage, ',', '.') AS DOUBLE) AS taux_source
            FROM lignes WHERE numero BETWEEN 1 AND 31
        )
        SELECT DISTINCT *, 100 * try_divide(reserve,capacite) AS taux FROM mesures
    """)


def verifier(df):
    bilan = df.selectExpr("count(*) AS n", "count(distinct jour,barrage) AS cles",
        "count(distinct jour) AS jours","count(distinct barrage) AS barrages",
        """count_if(barrage IS NULL OR barrage='' OR capacite IS NULL OR capacite<=0
            OR reserve IS NULL OR reserve NOT BETWEEN 0 AND capacite OR taux_source IS NULL
            OR abs(taux_source-taux)>0.1) AS anomalies""").first()
    print(bilan)
    if tuple(bilan) != (610,610,122,5,0):
        df.filter("taux_source IS NULL OR reserve IS NULL OR abs(taux_source-taux)>0.1").show(5,False)
        raise ValueError("Contrôle des fichiers août–novembre 2026 en échec. Export interrompu.")


def collecter(spark):
    # Les styles Excel de ces fichiers vérifiés sont très compressés.
    zip_poi = spark._jvm.org.apache.poi.openxml4j.util.ZipSecureFile
    seuil = zip_poi.getMinInflateRatio()
    df = None
    try:
        zip_poi.setMinInflateRatio(0.001)
        df = transformer(spark, lire(spark)).cache()
        verifier(df)
        df.write.mode("overwrite").parquet(PARQUET)
    finally:
        zip_poi.setMinInflateRatio(seuil)
        if df is not None:
            df.unpersist()


if __name__ == "__main__":
    from moteur import session
    spark = session(excel=True)
    collecter(spark)
    spark.stop()
