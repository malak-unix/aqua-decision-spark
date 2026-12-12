# AquaDecision | Suivi des réserves du Tensift

Prototype pédagogique à soumettre à validation avant de retenir définitivement le sujet. Le tableau de bord utilise PySpark local. Les données historiques sont incluses.

## Lancer depuis VS Code sous Windows

Ouvrir le dossier contenant app.py. Dans le terminal PowerShell, vérifier Java (JDK 17 ou 21) et Python 3.12. Choisir un chemin local court. La première installation de PySpark est volumineuse.

```powershell
java -version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Si Windows rencontre une erreur Hadoop ou winutils, utiliser VS Code avec WSL et un JDK Linux. Sous Linux avec Python 3.12 et Java 21, utiliser les commandes suivantes.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Attendre l’initialisation de Spark. Dans Flux simulé, lancer la lecture de novembre et attendre 30 jours et 150 mesures. Le redémarrage crée un nouveau flux temporaire. Les autres onglets exploitent l’historique complet indépendamment du flux. Pour le notebook, arrêter Streamlit avec Ctrl+C puis ouvrir AquaDecision.ipynb avec l’extension Jupyter et sélectionner le Python de .venv.

## Comprendre les fichiers

1. collecte.py récupère les quatre classeurs de sources.json et reconstruit data/tensift.csv. Commande facultative avec le Python de l’environnement activé, `python collecte.py`.
2. moteur.py nettoie les mesures, calcule les décalages et entraîne une régression MLlib. Exécuter `python moteur.py` pour vérifier les scores.
3. flux.py dépose un fichier par jour et calcule les agrégats du flux avec Spark SQL.
4. app.py présente la situation, le test et la simulation. Le notebook reprend les mêmes fonctions.

## Versionner après validation du sujet

Depuis le dossier du projet, vérifier le compte actif avec gh auth status. Le dépôt sera privé. Les fichiers Excel bruts et .venv sont exclus.

```powershell
git init -b main
git add .
git status
git commit -m "Initialiser AquaDecision et le pipeline Spark du Tensift"
gh repo create aqua-decision-spark --private --source=. --remote=origin --push
```

## Source et licence

[Situation journalière des barrages dans le bassin du Tensift](https://data.gov.ma/data/fr/dataset/situation-journaliere-des-barrages-dans-le-bassin-du-tensift), Agence du Bassin Hydraulique du Tensift. Données d’août à novembre 2026. La base dérivée data/tensift.csv, restructurée et convertie au format numérique, est mise à disposition sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
