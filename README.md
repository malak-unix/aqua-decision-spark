# AquaDecision | Spark 4.0.1 et Java 21

Suivi et prévision journalière des réserves de cinq barrages du Tensift. La chaîne de calcul utilise les DataFrames Spark, Spark SQL, Structured Streaming et MLlib. Les scripts Python assurent le transfert HTTP et la simulation des arrivées. Streamlit et Altair affichent les résultats. Aucun import de Pandas ou d’OpenPyXL, aucune conversion toPandas. NumPy est une dépendance de MLlib. Des bibliothèques auxiliaires peuvent installer des dépendances indirectes.

## Exécution dans VS Code sous Windows

Arrêter les anciennes sessions Streamlit ou notebook. Ouvrir le dossier contenant app.py dans PowerShell. Si le projet n’a pas encore de .venv, le créer avec `py -3.12 -m venv .venv`. Utiliser Java 21. Le script de démarrage cherche le JDK dans le dossier Java21 du profil utilisateur ou conserve le JDK déjà actif.

```powershell
. .\start.ps1
python -m pip install -r requirements.txt
python collecte.py
python moteur.py
python -m streamlit run app.py
```

Le premier lancement de collecte.py télécharge le connecteur [spark-excel](https://repo.maven.apache.org/maven2/dev/mauch/spark-excel_2.13/4.0.1_0.32.3-prerelease17/) pour Spark 4.0.1 / Scala 2.13. Cette version est une préversion. Le JAR est vérifié par SHA-256 et conservé dans .cache. Les quatre classeurs sont inclus dans l’archive. Ils sont téléchargés depuis les liens de sources.json si absents du dossier data/raw. La collecte crée ou remplace uniquement data/tensift_spark. L’ancien CSV n’est jamais lu. Une fois le Parquet produit, seuls start.ps1 et la commande Streamlit sont nécessaires pour une nouvelle démo.

En cas d’échec du téléchargement du JAR, préparer le dossier et copier le fichier depuis Maven Central puis relancer collecte.py.

```powershell
New-Item -ItemType Directory -Force .cache
curl.exe -fL --retry 4 "https://repo.maven.apache.org/maven2/dev/mauch/spark-excel_2.13/4.0.1_0.32.3-prerelease17/spark-excel_2.13-4.0.1_0.32.3-prerelease17.jar" -o .cache/excel.jar
```

Pour Linux ou WSL avec Python 3.12 et Java 21, créer et activer un environnement virtuel et exécuter les mêmes commandes Python. Si l’écriture Parquet échoue sous Windows en raison du support Hadoop local, WSL permet d’utiliser les fichiers du projet avec un environnement Python Linux distinct.

## Comprendre la chaîne

1. **collecte.py** lit les en-têtes et les données numériques séparément afin de conserver les décimales des réserves. La première colonne varie en novembre. Spark SQL applique STACK, des fenêtres par mois et position, des conversions et des contrôles. Les fichiers de cette édition sont identifiés par empreinte. Les styles très compressés nécessitent un seuil de compression Apache POI temporairement ajusté pendant la lecture locale, puis restauré. Le script est spécifique à ces quatre fichiers. Ne pas l’utiliser avec des classeurs inconnus.
2. **moteur.py** prépare le vecteur taux, variation et capacité. L’apprentissage exclut les cibles de novembre. MLlib ajuste une régression linéaire sur 450 exemples. Le test porte sur 150 cibles. Le taux inchangé sert de référence.
3. **flux.py** prépare trente lots Parquet. Le simulateur déplace un fichier par jour dans le dossier observé. Le flux est lu par readStream et alimente une table mémoire. Après chaque arrivée, Spark SQL applique les fenêtres sur les relevés déjà reçus et le 31 octobre. MLlib recalcule cinq prévisions pour le lendemain. La table mémoire convient à cette démonstration courte. Il faudrait limiter la rétention et persister l’état pour un flux de longue durée.
4. **app.py** propose trois onglets. Les indicateurs et les séries sont calculés par Spark, puis de petits résultats sont transmis à l’interface avec collect ou first. Le seuil de surveillance est illustratif.
5. **verification.py** compare les 150 prédictions du flux aux prédictions historiques pour les mêmes dates d’entrée et barrages. Cela teste la cohérence des calculs. La mesure de précision repose sur le test chronologique distinct.
6. **AquaDecision.ipynb** s’exécute depuis la racine, noyau Python 3.12 neuf avec Java 21 et SPARK_HOME non défini. Le terminal et le noyau VS Code peuvent avoir des variables distinctes. Pour hériter du bon environnement, fermer VS Code, activer start.ps1 dans PowerShell puis lancer `code .` depuis ce terminal. Sélectionner le noyau .venv. Ne pas lancer la collecte pendant que l’application lit les fichiers.

## Source

[Situation journalière des barrages dans le bassin du Tensift](https://data.gov.ma/data/fr/dataset/situation-journaliere-des-barrages-dans-le-bassin-du-tensift), Agence du Bassin Hydraulique du Tensift, août–novembre 2026. Données originales et base dérivée sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Le rapport et le déroulé oral se trouvent dans Rapport.md et Oral.md.
