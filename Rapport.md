# AquaDecision — Surveillance des barrages du Tensift

**Processus décisionnel Big Data · 5e année IA et Data · Décembre 2026**

## Décision étudiée

Comment repérer les barrages à surveiller et estimer leur taux de remplissage le lendemain ? Pour un responsable du suivi, le niveau du jour et son évolution permettent de choisir les mesures à examiner en priorité. Un seuil modifiable sert de repère pédagogique. Toute décision de gestion demanderait aussi des données sur les apports et les prélèvements.

## Du classeur au suivi quotidien

L’[Agence du Bassin Hydraulique du Tensift](https://data.gov.ma/data/fr/dataset/situation-journaliere-des-barrages-dans-le-bassin-du-tensift) publie les mesures journalières sous licence ODbL. Quatre fichiers Excel couvrent août à novembre 2026. Les en-têtes et les colonnes se décalent selon le mois. Le connecteur spark-excel lit chaque feuille. Spark SQL convertit les cinq couples réserve et taux en lignes avec STACK, associe les noms et capacités par fenêtre, puis écrit le résultat en Parquet. La clé est le couple jour et barrage. Les 610 lignes sont uniques et complètes.

Spark SQL détecte les réserves hors de l’intervalle de zéro à la capacité et recalcule le taux en pourcentage. L’écart avec les taux publiés ne dépasse pas 0,1 point. Le bilan global divise la somme des réserves par la somme des capacités. Ainsi, un petit barrage ne pèse pas autant qu’un grand. Sur la période, Lalla Takerkoust atteint le minimum observé de 58,39 %. Le 30 novembre, le taux le plus bas est celui de Sd Mohamed Ben Slimane El Jazouli, à 71,71 %. Le classement dépend donc de la date.

Le flux rejoue les trente journées de novembre. Un fichier apparaît par jour simulé. Structured Streaming lit les cinq lignes de chaque fichier, puis une requête SQL actualise les agrégats dans Streamlit. Le test a reçu 150 mesures. Cette simulation en mémoire sert à la démonstration. Le modèle est entraîné une fois sur les cibles antérieures à novembre. À chaque arrivée, Spark calcule les variations à partir des jours reçus et du 31 octobre, puis MLlib produit cinq estimations pour le lendemain. L’évaluation historique couvre les cibles du 1er au 30 novembre. La simulation produit des prévisions du 2 novembre au 1er décembre.

## Prévoir à un jour

Une régression linéaire Spark MLlib commune aux cinq barrages utilise le taux du jour, sa variation depuis la veille et la capacité. Le décalage lead fournit uniquement la cible du lendemain. La première journée manque de recul et la dernière n’a pas de cible connue. Il reste 450 exemples d’apprentissage et 150 tests. Le découpage se fait sur la date cible. Toutes les cibles de novembre sont réservées au test. Chaque jour, on utilise les mesures réellement disponibles pour prévoir le lendemain.

| Barrage | MAE régression | MAE taux inchangé |
|---|---:|---:|
| Yacoub El Mansour | 0,658 | 0,969 |
| Sd Mohamed Ben Slimane El Jazouli | 0,546 | 0,389 |
| Lalla Takerkoust | 0,498 | 0,896 |
| Bge My abdrhmane | 0,243 | 0,219 |
| Abou El Abess Sebti | 0,232 | 0,264 |
| **Ensemble** | **0,436** | **0,547** |

## Interprétation et limites

L’erreur absolue moyenne baisse de 20,4 % par rapport à la reconduction du dernier taux. La RMSE atteint 1,196 point, ce qui invite à examiner les journées présentant de grosses erreurs. Le modèle améliore trois séries sur cinq. À Sd Mohamed Ben Slimane El Jazouli et Bge My abdrhmane, la référence reste plus précise sur novembre. Il faudrait tester sur de nouveaux mois avant de choisir une méthode différente par barrage.

Quatre mois ne couvrent pas un cycle hydrologique. Le faible volume permet de vérifier le pipeline sans démontrer ses performances à grande échelle. Les estimations du 1er décembre ne sont pas évaluées. Un historique pluriannuel et des variables météorologiques disponibles au moment de la prévision renforceraient l’étude.
