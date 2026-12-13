"""Interface AquaDecision. Le calcul et la simulation restent dans moteur.py et flux.py."""
import time
from html import escape

import altair as alt
from pyspark.sql import functions as F
import streamlit as st

from moteur import session, analyser
from flux import rejouer

st.set_page_config(page_title="AquaDecision · Tensift", layout="wide")
sombre = st.context.theme.type == "dark"
accent, texte, grille = (("#5de3ce", "#c5d3df", "#354453") if sombre
                         else ("#00756e", "#40566c", "#dce5ea"))
palette = ([accent, "#80b3ff", "#ffbf62", "#d7aaff", "#ff8896"] if sombre else
           [accent, "#3369cc", "#b26000", "#8854c7", "#d44161"])

st.html("""
<style>
.stApp {--a:ACCENT; --muted:TEXTE; --line:GRILLE; --primary-color:var(--a)}
.stMainBlockContainer {max-width:1400px; padding:3.6rem 4% 3rem}
.brand,.leg,.key {display:flex; align-items:center; gap:12px}
.brand {font-size:28px; font-weight:750; letter-spacing:-1px; flex-wrap:wrap}
.brand:before {content:"";width:30px;height:30px;border-radius:55% 3px 55% 55%;background:var(--a);transform:rotate(-45deg) scale(.86);margin-right:3px}
.brand span {font-size:17px;font-weight:500;color:var(--muted);letter-spacing:0;margin-left:auto}
.stTabs [role=tablist] {gap:clamp(16px,3vw,48px);overflow-x:auto}
.stTabs [role=tab] {height:58px;white-space:nowrap}
.stTabs [role=tab] p {font-weight:600;font-size:19px}
.stTabs [aria-selected=true] {color:var(--a)!important}
.stTabs [data-baseweb=tab-highlight],.stTabs [data-baseweb=tab-list] > div {background-color:var(--a)!important;height:3px}
.stTabs [role=tabpanel] {padding-top:22px}
.stApp [data-testid=stWidgetLabel] p,.stApp [data-baseweb=select] *,
.stApp input,.stApp button p {font-size:17px!important}
.stApp [data-baseweb=select]>div,.stApp [data-baseweb=input],.stApp .stButton button {min-height:48px}
.stApp .stButton button[kind=primary] {background:#00756e;color:white;border:none;padding:10px 24px}
.stApp .stButton button[kind=primary]:hover {background:#005e58}
.stats {display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:5px 0 12px}
.stat,.sheet {border:1px solid var(--line);border-radius:16px;overflow:hidden}
.stat {padding:20px 24px; font-size:18px; line-height:1.35; font-weight:550}
.stat:first-child {background:#00665f;color:white;border-color:#00665f}
.stat strong {display:block;font-size:clamp(32px,3.2vw,46px);letter-spacing:-1.3px; margin:6px 0}
.stat small,.note,.leg {font-size:16px;color:var(--muted);font-weight:400;line-height:1.5}
.stat:first-child small {color:#d6fff7}
.section {font-size:25px; font-weight:700;letter-spacing:-.5px;line-height:1.35;margin:6px 0}
.leg {flex-wrap:wrap;gap:8px 22px}
.key {gap:8px}
.key i {width:20px;height:5px;border-radius:3px}
.sheet {overflow-x:auto}
.sheet table {width:100%;border-collapse:collapse;font-size:17px;font-variant-numeric:tabular-nums}
.sheet td,.sheet th {padding:15px 18px;text-align:right;border:0;white-space:nowrap}
.sheet th {font-weight:600;color:var(--muted);background:color-mix(in srgb,var(--a) 6%,transparent)}
.sheet td {border-top:1px solid var(--line)}
.sheet td:first-child,.sheet th:first-child {text-align:left;font-weight:600}
.sheet tr:hover {background:color-mix(in srgb,var(--a) 5%,transparent)}
.sheet .alert {font-weight:700;color:ALERTE}
@media(max-width:740px){
.stMainBlockContainer {padding:3.8rem 16px 2rem}
.stats {grid-template-columns:1fr;gap:8px}
.stat {padding:12px 16px;font-size:16px}
.stat strong {float:right;font-size:24px;margin:0 0 0 4px}
.stat small {display:block;font-size:14px}
.brand span {width:100%;margin:0}
.stTabs [role=tab] p {font-size:16px}
}
</style>
""".replace("ACCENT", accent).replace("TEXTE", texte).replace("GRILLE", grille)
   .replace("ALERTE", palette[4]))

st.html("""<div class="brand">
AquaDecision <span>Bassin du Tensift &nbsp; · &nbsp; Août – novembre 2026</span></div>""")


def nombre(x, dec=2):
    return f"{x:.{dec}f}".replace(".", ",")


def titre(t, detail=""):
    st.html(f'<div class="section">{escape(t)}</div><div class="note">{escape(detail)}</div>')


def cartes(*items):
    contenu = "".join(f'<div class="stat">{escape(t)}<strong>{escape(v)}</strong>'
                      f'<small>{escape(d)}</small></div>' for t, v, d in items)
    st.html(f'<div class="stats">{contenu}</div>')


def tableau(colonnes, lignes):
    entete = "".join(f"<th>{escape(c)}</th>" for c in colonnes)
    corps = ""
    for ligne in lignes:
        cellules = "".join('<td class="{}">{}</td>'.format(
            "alert" if v == "À surveiller" else "", escape(str(v))) for v in ligne)
        corps += f"<tr>{cellules}</tr>"
    st.html(f'<div class="sheet"><table><thead><tr>{entete}</tr></thead>'
            f'<tbody>{corps}</tbody></table></div>')


def graphique(donnees, prevision=False):
    """Une colonne par courbe, avec les dates en index."""
    noms = list(dict.fromkeys(r["serie"] for r in donnees))
    couleurs = palette[:len(noms)]
    st.html('<div class="leg">' + "".join(
        f'<span class="key"><i style="background:{c}"></i>{escape(n)}</span>'
        for n, c in zip(noms, couleurs)) + '</div>')
    long = alt.Data(values=[dict(date=r["date"].isoformat(), serie=r["serie"],
                                  taux=r["taux"], valeur=nombre(r["taux"])+" %") for r in donnees])
    # UTC préserve le jour des mesures, quel que soit le fuseau du navigateur.
    enc = dict(
        x=alt.X("date:T", scale=alt.Scale(type="utc"),
                axis=alt.Axis(format="%d/%m",tickCount=min(8,len(donnees)//len(noms)),grid=False,labelOverlap=True)),
        y=alt.Y("taux:Q",scale=alt.Scale(zero=False, padding=15),
                axis=alt.Axis(tickCount=6,labelExpr="datum.label + ' %'")),
        color=alt.Color("serie:N",legend=None,scale=alt.Scale(domain=noms,range=couleurs)),
        tooltip=[alt.Tooltip("date:T",title="Jour",format="%d/%m/%Y"),
                 alt.Tooltip("serie:N",title="Série"),alt.Tooltip("valeur:N",title="Taux")])
    if prevision:
        enc["strokeDash"] = alt.StrokeDash("serie:N",legend=None,
            scale=alt.Scale(domain=noms, range=[[1,0],[9,5],[3,5]]))
    courbes = (alt.Chart(long).mark_line(strokeWidth=3,point=len(donnees)//len(noms)<10)
               .encode(**enc).properties(height=330)
               .configure_axis(title=None,labelFontSize=15,labelPadding=10,labelColor=texte,
                               domain=False,ticks=False,gridColor=grille)
               .configure_view(stroke=None))
    st.altair_chart(courbes, width="stretch", theme=None)


spark = st.cache_resource(session, show_spinner="Démarrage de Spark…")()


@st.cache_resource(show_spinner="Calcul des indicateurs et des prévisions…")
def charger():
    return analyser(spark)


df, pred, scores, modele = charger()
suivi, test, live = st.tabs(["Réserves", "Prévisions J+1", "Flux simulé"])
with suivi:
    gauche, milieu, droite = st.columns([2, 1, 1], vertical_alignment="center")
    with gauche:
        titre("Suivi des réserves", "5 barrages · Relevés journaliers")
    jours = [r.jour for r in df.select("jour").distinct().orderBy(F.desc("jour")).collect()]
    jour = milieu.selectbox("Date du bilan", jours, format_func=lambda j: j.strftime("%d/%m/%Y"))
    seuil = droite.number_input("Seuil de surveillance (%)", 0, 100, 70)
    bilan = df.where(F.col("jour")==jour).withColumn("alerte", F.col("taux") < seuil)
    kpi = bilan.selectExpr("sum(reserve) AS total","sum(capacite) AS capacite",
                           "100*sum(reserve)/sum(capacite) AS global_pct",
                           "count_if(alerte) AS n").first()
    details = bilan.orderBy("taux").collect()
    bas = details[0]
    total, capacite = kpi.total, kpi.capacite
    cartes(("Remplissage global", nombre(kpi.global_pct)+" %", "Pondéré par la capacité"),
           ("Réserve totale", nombre(total)+" Mm³", f"Sur {nombre(capacite)} Mm³ de capacité"),
           ("Taux le plus bas", nombre(bas.taux)+" %", bas.barrage))
    titre("Évolution du remplissage")
    graphique(df.where(F.col("jour")<=jour).selectExpr("jour AS date","barrage AS serie","taux")
              .orderBy("serie","date").collect())
    n = kpi.n
    titre("Détail par barrage", f"{n} sur 5 sous le seuil indicatif de {seuil} %. Ce seuil est réservé à la démonstration.")
    tableau(["Barrage","Capacité (Mm³)","Réserve (Mm³)","Remplissage","Suivi"],
            [(r.barrage,nombre(r.capacite),nombre(r.reserve),nombre(r.taux)+" %",
              "À surveiller" if r.alerte else "Au seuil ou au-dessus") for r in details])

with test:
    gain = scores["gain"]
    titre("Prévision du lendemain", f"Novembre 2026 · {scores['n']} prévisions évaluées · Erreurs en points de remplissage")
    cartes(("Erreur moyenne absolue",nombre(scores["mae_ml"],3),"Régression linéaire · MAE"),
           ("Erreur de référence",nombre(scores["mae_reference"],3),"Taux de la veille · MAE"),
           ("RMSE du modèle",nombre(scores["rmse_ml"],3),"Racine de l’erreur quadratique moyenne"))
    titre("Mesures et prévisions", f"Sur les cinq barrages, la régression réduit l’erreur absolue moyenne de {nombre(gain,1)} % par rapport au taux de la veille." if gain>0 else "La référence est au moins aussi précise en moyenne.")
    noms = [r.barrage for r in df.select("barrage").distinct().orderBy("barrage").collect()]
    nom = st.selectbox("Barrage", noms, index=2)
    courbe = (pred.where(F.col("barrage")==nom)
              .where("demain >= DATE '2026-11-01' AND cible IS NOT NULL")
              .selectExpr("demain AS date", """stack(3, 'Mesure réelle', cible,
                            'Prévision du modèle', prediction, 'Taux de la veille', taux)
                            AS (serie,taux)""").orderBy("date","serie"))
    graphique(courbe.collect(),True)
    titre("Estimations du 1er décembre", "Les mesures du 1er décembre ne sont pas disponibles pour vérification.")
    tableau(["Barrage","Taux du 30 novembre","Prévision à J+1"],
            [(r.barrage,nombre(r.taux)+" %",nombre(r.prediction)+" %")
             for r in pred.where(F.col("jour")==jours[0]).orderBy("prediction").collect()])

with live:
    titre("Simulation de novembre", "Spark lit les relevés de cinq barrages, un fichier par jour, dans l’ordre chronologique.")
    demarrer = st.button("Démarrer la simulation", type="primary")
    resume, barre, zone = st.empty(), st.empty(), st.empty()

    def afficher(historique, previsions):
        dernier = historique[-1] if historique else None
        cartes_flux = resume.container()
        with cartes_flux:
            cartes(("Jours traités",f"{len(historique)} / 30","Novembre 2026"),
                   ("Mesures reçues",str(len(historique)*5),"150 mesures attendues"),
                   ("Remplissage global",nombre(dernier.taux_global)+" %" if dernier else "—",
                    dernier.jour.strftime("%d/%m/%Y") if dernier else "En attente du premier relevé"))
        barre.progress(len(historique)/30)
        if dernier:
            with zone.container():
                titre("Prévision pour le "+dernier.demain.strftime("%d/%m/%Y"),
                      "Calculée avec les relevés reçus et le modèle entraîné avant novembre.")
                tableau(["Barrage","Taux prévu"],[(r.barrage,nombre(r.prediction)+" %") for r in previsions])
                titre("Remplissage du bassin", "Simulation terminée" if len(historique)==30 else "Simulation en cours…")
                graphique([dict(date=r.jour,serie="Taux pondéré",taux=r.taux_global) for r in historique])
                titre("Derniers relevés")
                tableau(["Jour","Barrages","Réserve (Mm³)","Remplissage"],
                        [(r.jour.strftime("%d/%m/%Y"),r.barrages,nombre(r.reserve_mm3),nombre(r.taux_global)+" %")
                         for r in historique[-5:][::-1]])

    if demarrer:
        historique = []
        st.session_state.flux = (historique, [])
        afficher(historique, [])
        for lot in rejouer(spark,df,modele):
            historique.append(lot[0])
            st.session_state.flux = (historique,lot)
            afficher(historique,lot)
            time.sleep(0.4)
    else:
        afficher(*st.session_state.get("flux", ([], [])))

st.caption("Source · Agence du Bassin Hydraulique du Tensift · data.gov.ma · ODbL")
