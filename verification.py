from moteur import session, analyser
from flux import rejouer

if __name__ == "__main__":
    spark = session()
    historique, pred, scores, modele = analyser(spark)
    print(scores,flush=True)
    assert scores["n"] == 150
    # Comparaison indépendante du calcul en flux à la prévision historique.
    attendus = {(r.jour,r.barrage): r.prediction for r in pred.where("jour >= DATE '2026-11-01'").collect()}
    for i, lot in enumerate(rejouer(spark,historique,modele),1):
        for r in lot:
            assert abs(r.prediction-attendus.pop((r.jour,r.barrage))) < 1e-7
        print(i, lot[0].jour, lot[0].taux_global,flush=True)
    assert not attendus and i == 30
    print("OK : 30 lots, 150 prévisions identiques.")
    spark.stop()
