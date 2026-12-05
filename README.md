# ha-luminus

Système Home Assistant qui calcule **automatiquement, chaque jour**, le prix
et le coût de ton électricité pour le contrat **Luminus Comfy Electricité**
(fixe), à Léglise, province de Luxembourg — réseau **ELIA (transport) + ORES
Luxembourg (distribution)**, régime **prosumer** avec compteur communicant.

> Les tarifs ci-dessous ont été **validés contre un vrai décompte annuel
> Luminus** (01.12.2024 → 30.11.2025), pas seulement contre la fiche
> tarifaire générique — voir "Vérification contre un vrai décompte" plus bas
> pour la méthode et les écarts trouvés.

Toute la tarification (prix de l'énergie, coûts réseau ORES, taxes, TVA,
remises de fidélité) reste modifiable **depuis l'interface Home Assistant**,
sans toucher au code — pratique pour les adaptations de prix en cours
d'année (indexation Luminus, nouveaux tarifs ORES au 1er janvier, etc.).

Deux façons de l'installer :

- **Intégration HACS** (`custom_components/luminus_comfy/`) — recommandée,
  installation/mise à jour en un clic, configuration guidée par formulaire.
  Toute la logique de calcul est identique à la version YAML, les formules
  ont juste été portées telles quelles.
- **Package YAML** (`packages/`) — méthode historique, toujours
  fonctionnelle, utile si tu préfères tout voir/modifier en texte.

## Installation via HACS (recommandée)

1. Dans HACS → les trois points en haut à droite → **Dépôts personnalisés**
   → ajoute l'URL de ce repo (`https://github.com/kevin14389/ha-luminus`),
   catégorie **Intégration**.
2. Installe "Luminus Comfy Électricité" depuis HACS, puis redémarre Home
   Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration** →
   cherche "Luminus Comfy Électricité".
4. Sélectionne tes 4 capteurs de compteur communicant (prélèvement et
   injection, heures pleines et creuses, en kWh) dans le formulaire — tu
   peux les changer plus tard via **Configurer** sur l'intégration, sans
   la réinstaller. Des compteurs journaliers (`utility_meter`) comme des
   index qui ne reviennent jamais à zéro conviennent.
5. Toutes les entités sont créées automatiquement (voir le tableau de
   correspondance ci-dessous) avec les valeurs par défaut déjà validées
   contre un vrai décompte Luminus. Ajuste-les si ta situation diffère.

### Si tu migres depuis le package YAML

Les deux versions peuvent cohabiter sans conflit (noms d'entités
différents), mais pour éviter les doublons de calcul, désactive le
package YAML en renommant ou supprimant
`packages/luminus_comfy_electricite.yaml` une fois l'intégration HACS
configurée. Les entités `sensor.luminus_*` gardent exactement les mêmes
noms (tes cartes Lovelace existantes continuent de fonctionner) ; seules
les aides changent de préfixe :

| Package YAML | Intégration HACS |
|---|---|
| `input_number.luminus_*` | `number.luminus_*` |
| `input_boolean.luminus_*` | `switch.luminus_*` |
| `input_datetime.luminus_*` | `date.luminus_*` |
| `input_button.luminus_appliquer_correction_manuelle` | `button.luminus_appliquer_correction_manuelle` |
| `sensor.luminus_*` | `sensor.luminus_*` (inchangé) |

Côté stockage interne, l'intégration HACS garde les accumulateurs
mensuel/annuel et le cumul de période dans un fichier dédié
(`.storage/luminus_comfy_<id>`) plutôt que dans des `input_number` — plus
robuste face au bug de reset rencontré avec la version YAML après une
mise à jour Home Assistant (voir plus bas), sans garantie absolue que ça
l'élimine complètement si la cause était plus profonde.

### Historique mensuel (consommation, production, coût par mois)

L'intégration HACS archive automatiquement chaque mois terminé
(`sensor.luminus_historique_mensuel`, attribut `mois` = liste détaillée)
avec la consommation, la production, le coût total réel, le prix moyen
par kWh et le solde net. Les mois à venir se remplissent tout seuls au
fur et à mesure. L'attribut `total_annee` du même capteur donne le total
cumulé de l'année en cours (mois archivés + progression du mois en
cours), pour un total de tout sans avoir à additionner les mois
toi-même.

**Pour importer l'historique déjà disponible sur MyOres** (ex. depuis le
01/01/2026, avant l'installation de l'intégration) : va dans **Outils de
développement → Actions**, cherche le service **"Luminus Comfy
Électricité : Définir un mois dans l'historique"**, et renseigne pour
chaque mois :
- `mois` : `2026-01` pour janvier, `2026-02` pour février, etc.
- `consommation_kwh` et `production_kwh` : les totaux du mois depuis MyOres.

Le coût total, le prix moyen par kWh et le solde net sont **calculés et
remplis automatiquement** à partir des tarifs actuellement configurés
(`number.luminus_prix_energie_taxes_ttc`, etc.) — rien d'autre à
remplir. Un mois saisi manuellement de cette façon n'est **jamais écrasé
automatiquement** par l'archivage mensuel, même après l'installation de
l'intégration.

Exemple de carte Lovelace (type Markdown) pour afficher l'historique :

```yaml
type: markdown
title: Historique mensuel - Luminus
content: >
  {% set total = state_attr('sensor.luminus_historique_mensuel', 'total_annee') %}
  ## {{ now().year }} - Total de l'année

  **Consommation :** {{ total.consommation_kwh }} kWh
  **Production :** {{ total.production_kwh }} kWh
  **Prix :** {{ total.cout_total_eur }} €
  **Coût kWh :** {{ total.prix_moyen_kwh }} €/kWh
  **Solde NET :** {{ total.solde_net_kwh }} kWh

  ===

  {% for m in state_attr('sensor.luminus_historique_mensuel', 'mois') | reverse %}
  ### {{ m.mois_label }}
  **Consommation :** {{ m.consommation_kwh }} kWh
  **Production :** {{ m.production_kwh }} kWh
  **Prix :** {{ m.cout_total_eur }} €
  **Coût kWh :** {{ m.prix_moyen_kwh }} €/kWh
  **Solde NET :** {{ m.solde_net_kwh }} kWh
  {% if m.source == 'manuel' %}*(saisi manuellement)*{% endif %}

  ---
  {% endfor %}
```

Le total de l'année (tout en haut de la carte) s'actualise en continu : il
additionne les mois déjà archivés **et** la progression du mois en cours,
donc il reste à jour même avant la clôture du mois.

**Important : importe toujours les mois dans l'ordre chronologique**
(janvier, puis février, puis mars, ...). Le plafonnement à 0 du net
facturable (prosumer sans compensation d'injection) se fait sur le
cumul de l'ensemble de la période tarifaire, pas mois par mois
isolément : un mois très producteur (ex. été) doit pouvoir compenser
les mois précédents de la même période au lieu d'être plafonné à 0 pour
lui-même. Chaque mois importé reprend le cumul du mois précédent — si
les mois sont importés dans le désordre ou avec un trou, ce cumul (et
donc le coût calculé) sera faussé.

**Limite connue** : pour un mois saisi manuellement, le coût est
recalculé à partir des tarifs **actuels** (pas forcément ceux en
vigueur ce mois-là si un changement de prix a eu lieu entre-temps) et
sans détail jour par jour (l'export MyOres ne donne que des totaux
mensuels, donc si le tarif a changé en cours de mois, tout le mois est
calculé avec un seul tarif) — une approximation raisonnable, mais
potentiellement différente de quelques centimes du vrai décompte
Luminus. Pour les mois archivés automatiquement par l'intégration, le
coût est toujours exact (accumulé jour par jour avec le bon tarif à
chaque fois).

## Fonctionnement de l'intégration HACS (depuis la version 2.0.0)

**Comptage de l'énergie.** L'intégration relève chaque changement de
valeur des 4 capteurs sources et ajoute la différence à ses propres
compteurs du jour (`sensor.luminus_conso_jour`,
`sensor.luminus_injection_jour`). Juste après minuit (00:00:30), la
clôture verse ces compteurs dans le mois et les remet à zéro. Chaque kWh
est compté exactement une fois :

- Home Assistant arrêté à minuit : la journée est clôturée au
  redémarrage, sans rien perdre ni compter deux fois (le coût fixe est
  compté pour chaque jour écoulé) ;
- capteur source momentanément indisponible : ce qu'il a mesuré entre-temps
  est repris à son retour ;
- clôture lancée deux fois (redémarrage pile à minuit) : sans effet.

**Sauts impossibles.** Si un capteur source augmente d'un coup plus
que ce qu'un raccordement domestique peut fournir (plus de 100 kWh +
50 kWh par heure écoulée depuis son relevé précédent), le saut est
ignoré et une notification "Saut de compteur ignoré" le signale. Cas
typique : le lecteur du compteur (P1) redémarre, l'index passe par 0
puis revient, et l'`utility_meter` qui sert de source compte tout l'index
comme consommation du jour. (Décocher "Réinitialisation périodique" sur
l'`utility_meter` n'y change rien : il compte ce saut quel que soit ce
réglage.) L'énergie tirée pendant les quelques secondes du redémarrage
n'est pas comptée.

**Corriger les jours déjà clôturés du mois en cours.** Le service
**"Corriger le mois en cours"** (`luminus_comfy.corriger_mois_en_cours`,
champs `consommation_kwh` et `production_kwh`) remplace les kWh prélevés
et injectés du 1er du mois jusqu'à hier par les vraies valeurs (MyOres),
et ajuste le coût du mois et le cumul de période de la différence. Le
coût fixe et les corrections manuelles déjà appliquées sont conservés ;
la journée en cours n'est pas touchée. À ne pas utiliser si le prix a
changé depuis le début du mois.

**Tarifs.** Les calculs lisent directement la valeur des entités
`number` / `switch` / `date` de l'intégration, pas leur entity_id : les
renommer ne casse rien.

**Cumul net de la période tarifaire.**
`sensor.luminus_net_cumule_periode` affiche le solde prélèvement −
injection (kWh) depuis le dernier changement de prix, jours clôturés
uniquement. C'est lui qui détermine quelle part de l'injection compense
l'énergie prélevée (voir "Compensation prélèvement / injection"). Si le
suivi quotidien n'a pas tourné pendant un moment, recale-le avec le
service **"Définir le cumul net de la période tarifaire"**
(`luminus_comfy.definir_cumul_periode`, champ `cumul_kwh`).

**Corrections manuelles.** Saisis un montant (positif ou négatif) dans
l'entité `number`, puis appuie sur le bouton correspondant ; le montant
est remis à 0 après application.

| Bouton | Montant | Effet |
|---|---|---|
| `button.luminus_appliquer_correction_manuelle` | `number.luminus_correction_manuelle` | mois **et** année |
| `button.luminus_appliquer_correction_mois` | `number.luminus_correction_manuelle_mois` | mois seul, l'année ne bouge pas |
| `button.luminus_appliquer_correction_annee` | `number.luminus_correction_manuelle_annee` | année seule, le mois ne bouge pas |

**Perte du fichier de données.** Si le fichier
`.storage/luminus_comfy_<id>` disparaît alors que l'intégration est
installée depuis plusieurs jours, une notification le signale au
démarrage au lieu de laisser les totaux repartir de zéro en silence.

**Tests.** Le dossier `tests/` exécute l'intégration dans le banc d'essai
officiel de Home Assistant (installation, comptage, passages de minuit
avec de vrais `utility_meter`, redémarrages, changement de mois, prix
programmé, corrections, import d'historique). Ils tournent
automatiquement sur GitHub à chaque modification, sur Home Assistant
2026.2 et 2026.10, avec les contrôles `hassfest` et HACS. En local :

```bash
pip install -r requirements_test.txt   # Python 3.13
pytest
```

## Installation manuelle (package YAML, méthode historique)

1. Copie le dossier `packages/` de ce repo dans ton dossier de configuration
   Home Assistant (à côté de `configuration.yaml`).
2. Dans `configuration.yaml`, assure-toi que les packages sont chargés :

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

3. Vérifie les 4 entités sources du compteur communicant, référencées dans
   le premier bloc `template:` de `packages/luminus_comfy_electricite.yaml` :
   `sensor.daily_energy_delivered_peak` / `_offpeak` (prélèvement jour/nuit)
   et `sensor.daily_energy_returned_peak` / `_offpeak` (injection jour/nuit).
   Si ces entity_id changent un jour (changement d'intégration, etc.),
   mets-les à jour à cet endroit.
4. Redémarre Home Assistant (nécessaire pour que les nouvelles aides
   `input_number` / `input_boolean` / `input_datetime` apparaissent).
5. Va dans **Paramètres > Appareils et services > Aides** pour vérifier /
   ajuster les valeurs tarifaires (elles sont pré-remplies avec les tarifs de
   la fiche Luminus juillet 2025).

## Entités créées

### Prélèvement et injection combinés (`template`, jour+nuit additionnés)
- `sensor.luminus_prelevement_total` — prélèvement réseau total (kWh)
- `sensor.luminus_injection_totale` — injection réseau totale (kWh)

### Compteurs journaliers/mensuels/annuels (`utility_meter`)
- `sensor.luminus_conso_jour` / `_mois` / `_annee` — prélèvement brut (kWh)
- `sensor.luminus_injection_jour` / `_mois` / `_annee` — injection (kWh)

### Prix et coûts (`template`)
- `sensor.luminus_prix_energie_taxes_ttc` — taux énergie + taxes (c€/kWh),
  s'applique au prélèvement **net**
- `sensor.luminus_prix_reseau_ttc` — taux réseau ELIA+ORES (c€/kWh),
  s'applique au prélèvement **brut**
- `sensor.luminus_prix_kwh_ttc` — somme des deux, taux informatif "tout
  compris" (à utiliser comme "entité de prix" dans le Tableau de bord
  Énergie de Home Assistant si tu veux une estimation simple)
- `sensor.luminus_prix_kwh_eur` — `luminus_prix_kwh_ttc` en EUR/kWh
- `sensor.luminus_conso_nette_jour` — prélèvement − injection du jour (kWh,
  **peut être négatif** un jour très productif)
- `sensor.luminus_cout_fixe_journalier` — quote-part journalière des coûts
  fixes (redevance Luminus + terme fixe GRD), en €
- `sensor.luminus_cout_variable_jour` — coût variable du jour : (net ×
  prix énergie+taxes) + (brut × prix réseau), en €
- `sensor.luminus_cout_total_jour` — coût total du jour (variable + fixe), en €
- `sensor.luminus_cout_total_mois` / `sensor.luminus_cout_total_annee` —
  total réel cumulé du mois / de l'année en cours (voir "Changement de tarif
  en cours d'année" ci-dessous)

### Automations
- **Résumé quotidien** (00h00m30 — juste après minuit) : calcule le coût de
  la journée qui vient de se terminer à partir des attributs `last_period`
  des `utility_meter` (capture exacte du cycle qui vient de se terminer,
  sans aucune perte), envoie une notification persistante, et l'ajoute aux
  accumulateurs mensuel/annuel (`input_number.luminus_cout_accumulateur_mois`
  / `_annee`, entités internes à ne pas modifier à la main).
- **Reset mensuel** (00h01 le 1er du mois) et **reset annuel** (00h02 le
  1er janvier) : remettent les accumulateurs à 0 pour démarrer la nouvelle
  période.
- **Changement de prix programmé** (vérifié chaque heure) : applique
  automatiquement `input_number.luminus_prix_energie_ttc_prochain` à la date
  prévue si `input_boolean.luminus_changement_prix_programme` est activé,
  et remet `input_number.luminus_net_cumule_periode` à 0 (nouvelle période
  tarifaire, voir "Compensation prélèvement / injection" ci-dessous).
- **Correction manuelle** : sur pression du bouton
  `input_button.luminus_appliquer_correction_manuelle`, ajoute
  `input_number.luminus_correction_manuelle` aux accumulateurs mensuel/
  annuel puis la remet à 0.

## Aides tarifaires modifiables (à adapter quand les tarifs changent)

| Aide | Source | Valeur initiale |
|---|---|---|
| `input_number.luminus_prix_energie_ttc` | Décompte annuel, tarif en vigueur depuis le 23.09.2025 | 18,73 c€/kWh |
| `input_number.luminus_redevance_fixe_annuelle` | Décompte annuel | 65,00 €/an |
| `input_number.luminus_cout_energie_verte` | Décompte annuel, dernier trimestre connu (Q3 2025) | 2,8281 c€/kWh |
| `input_number.ores_cout_reseau_variable` | ELIA + ORES combinés, moyenne réelle du dernier décompte annuel | 17,61 c€/kWh |
| `input_number.ores_terme_fixe_grd` | ORES (décompte annuel) | 13,06 €/an |
| `input_number.taxe_accise_special` | SPF Finances, taux réformé 2025 (décompte annuel) | 4,7480 c€/kWh |
| `input_number.taxe_cotisation_energie` | Région wallonne (décompte annuel) | 0,1927 c€/kWh |
| `input_number.taxe_redevance_raccordement` | Région wallonne (décompte annuel) | 0,0750 c€/kWh |
| `input_number.taux_tva` | TVA électricité (Belgique) | 6 % |
| `input_number.remise_fidelite_12_mois` | Promo Luminus domiciliation | 5 % |
| `input_number.remise_fidelite_24_mois` | Promo Luminus domiciliation | 10 % |
| `input_boolean.luminus_remise_fidelite_active` | À activer si tu payes par domiciliation | Désactivé |
| `number.luminus_remise_fidelite_domiciliation_kwh` | Remise fixe par kWh net, en plus (ou à la place, à vérifier) du % ci-dessus - active seulement si le switch ci-dessus est actif | 0 (inactif) |
| `number.luminus_ristorno_credit_journalier` | Crédit "Ristorno" journalier (€ TTC/jour) pour production décentralisée ≤10kWe sur compteur digital - valeur spécifique au décompte, à vérifier chaque année | 0 (inactif) |
| `input_datetime.luminus_date_debut_contrat` | Date de début de ton contrat Luminus | à ajuster |
| `input_number.luminus_prix_energie_ttc_prochain` | Prochain prix énergie, à programmer à l'avance | 0 (inactif) |
| `input_datetime.luminus_prix_energie_date_effet` | Date d'entrée en vigueur du prochain prix | à ajuster |
| `input_boolean.luminus_changement_prix_programme` | Active le changement de prix programmé | Désactivé |
| `input_number.luminus_correction_manuelle` | Montant (€) à ajouter/retirer manuellement aux totaux | 0 |

## Hypothèses et simplifications

- **Pas de tarif prosumer forfaitaire.** Contrairement à ma première
  version (erreur corrigée après analyse d'un vrai décompte), le tarif
  prosumer (€/kW/an) ne s'applique qu'aux compteurs analogiques inversés.
  Avec un compteur digital, ELIA + ORES facturent le réseau sur le
  prélèvement **brut**, avec un "Ristorno" (remise) pour la production
  décentralisée — un mécanisme trop fin pour être reproduit composante par
  composante. À la place, `ores_cout_reseau_variable` est un taux **moyen
  réel**, calculé une fois par an à partir de ton décompte (voir
  "Vérification contre un vrai décompte"), qui redonne le bon coût annuel
  total.
- **TVA 6 %**, appliquée globalement sur l'énergie (après remise éventuelle)
  + coûts énergie verte + coût réseau + taxes. La redevance fixe annuelle
  Luminus (65 €/an) est déjà TVA incluse sur le décompte et n'est donc pas
  re-majorée.
- **Droit d'accise spécial** : la réforme des accises de 2025 a changé ce
  taux en cours d'année (voir `luminus.be/reforme-accises`) — la valeur
  retenue (4,7480 c€/kWh) est celle constatée sur le dernier décompte, pas
  celle de l'ancienne fiche tarifaire par tranche de consommation.
- **Redevance de raccordement** : appliquée sur l'ensemble de la
  consommation, sans tenir compte de l'exemption réglementaire des 100
  premiers kWh/an (montant negligeable : 0,075 c€/kWh).

## Vérification contre un vrai décompte

La première version de ce système reposait uniquement sur la fiche
tarifaire générique Luminus (destinée aux nouveaux clients), qui a mené à
deux erreurs corrigées après analyse d'un vrai décompte annuel (période
01.12.2024-30.11.2025) :

1. **Un tarif prosumer forfaitaire (434,80 €/an) qui ne s'applique pas à ce
   contrat** — le vrai décompte montre un "Ristorno" (remise, pas un
   forfait) pour la production décentralisée, propre au régime "compteur
   digital + prélèvement brut" (voir ci-dessus).
2. **Les "coûts énergie verte" totalement absents du calcul** (~2,83
   c€/kWh, une ligne bien réelle et non négligeable du décompte).

Méthode utilisée pour `ores_cout_reseau_variable` (le taux combiné
ELIA+ORES) : à partir de la section "Electricité : Détails de votre
montant" du décompte —

```
(Montant à payer pour ELIA + Montant à payer pour ORES Luxembourg
 − total des lignes "Terme Fixe")
 ÷ consommation BRUTE totale prélevée (kWh, même base que `prix_reseau_ttc`
   dans calculations.py - le réseau est TOUJOURS appliqué au brut, jamais au net)
 × 100  →  c€/kWh
```

⚠️ **Erreur corrigée (découverte en comparant à un import MyOres
indépendant)** : la valeur 17,61 c€/kWh encore utilisée par défaut avait
été calculée en divisant par la consommation **nette** (6.311,33 kWh)
alors que le code multiplie ce taux par le prélèvement **brut** —
incohérence entre la formule de calibration et son usage réel. Pour le
même décompte, avec le prélèvement brut réel (10.937 kWh) : `1.111,32 ÷
10.937 × 100 ≈ 10,16 c€/kWh`, bien plus proche du tarif ELIA+ORES publié
(~13-14 c€/kWh HTVA selon la synthèse CWaPE) une fois qu'on tient compte
du Ristorno. **Si tu utilises cette méthode de calibration par décompte
réel, divise toujours par le prélèvement brut, pas par le net** — le
nombre 17,61 stocké par défaut sur les installations existantes doit être
corrigé manuellement (c'est une entité `number` éditable, pas besoin de
mise à jour du code).

**Limite connue** : comme le ratio prélèvement brut/net dépend de ta
production solaire (donc de la saison), ce taux moyen sous-estime
probablement le coût réseau réel en hiver (peu de solaire, brut ≈ net) et
le surestime un peu en été (forte autoconsommation) — mais il redonne le
bon total sur une année complète, ce qui est cohérent avec l'objectif de ce
système (suivi/estimation, pas facture officielle). Recalcule cette
formule à chaque nouveau décompte annuel pour rester calé sur la réalité.
Alternative plus précise si tu connais le tarif ELIA+ORES publié de
l'année ET le crédit Ristorno réel : utilise directement le tarif publié
dans `ores_cout_reseau_variable`, et renseigne `ristorno_credit_journalier`
séparément (voir plus haut) plutôt que de tout mélanger dans un seul taux
moyen.

## Compensation prélèvement / injection

Ton compteur communicant expose deux registres séparés (prélèvement et
injection, chacun avec un sous-registre jour/nuit) — le système additionne
peak+offpeak pour chacun.

**Règle appliquée** (ce contrat n'a **aucune compensation d'injection** —
confirmé par Luminus, pas de rachat de l'excédent avant 2030 minimum), et
reproduit la façon dont Luminus facture réellement (confirmé sur un vrai
décompte : le net prélèvement−injection est regroupé **par période
tarifaire**, entre deux changements de prix — pas jour par jour) :

- **Énergie + taxes** : le système garde un cumul **non plafonné** du
  solde net (prélèvement − injection) depuis le dernier changement de prix
  (`input_number.luminus_net_cumule_periode`, interne). Chaque jour, seule
  la portion qui fait dépasser ce cumul au-dessus de zéro est facturée —
  un jour très négatif (grosse injection) compense donc les autres jours
  de la **même période tarifaire**, exactement comme sur ton décompte
  annuel. Le cumul repart à 0 à chaque nouveau changement de prix
  appliqué (nouvelle période). **Jamais de montant négatif** au global sur
  une période : sans compensation contractuelle, Luminus ne te doit rien
  au-delà de zéro.
- **Réseau** (ELIA+ORES) : toujours calculé sur le prélèvement **brut** du
  jour, en entier, jamais réduit par l'injection ni par le cumul de
  période. Tu payes toujours le transport de ce que tu tires réellement du
  réseau, jour par jour.

Exemple concret (celui qui a servi à valider la formule) : dans la même
période tarifaire, jour 1 tu prélèves 5 kWh et injectes 50 kWh, jour 2
pareil, jour 3 tu prélèves 20 kWh sans injecter.
- Cumul : jour1 → −45, jour2 → −90, jour3 → −70 (toujours négatif au
  global sur ces 3 jours).
- Énergie+taxes facturée les 3 jours : **0 €** au total (le cumul ne
  repasse jamais au-dessus de 0).
- Réseau facturé : sur 5 + 5 + 20 = **30 kWh** de prélèvement brut, peu
  importe l'injection.

`sensor.luminus_conso_nette_jour` affiche le solde du jour **isolé**, non
plafonné (peut être négatif) — c'est un indicateur informatif, distinct du
cumul de période qui sert réellement au calcul du coût.

**Limite connue** : si Luminus t'accorde un jour une vraie compensation
d'injection (ou si le régime "Injection: variable" s'active en 2030 comme
annoncé), il faudra revoir cette logique — un vrai contrat de rachat
changerait la règle ci-dessus.

## Changement de tarif en cours d'année (ex. indexation Luminus en septembre)

Le système gère ça correctement, sans rien recalculer manuellement :

- Chaque jour, `sensor.luminus_cout_total_jour` est calculé avec le prix en
  vigueur **ce jour-là**, puis figé juste après minuit (voir "Résumé
  quotidien" ci-dessus) dans les accumulateurs mensuel/annuel.
- Si tu changes `input_number.luminus_prix_energie_ttc` (ou n'importe quel
  autre tarif) en cours de mois, seuls les jours **suivant** le changement
  utilisent le nouveau prix. Les jours précédents restent comptabilisés au
  prix d'avant, aussi bien dans l'historique de `sensor.luminus_cout_total_jour`
  que dans les totaux mensuel/annuel.
- Exemple concret : si tu modifies le prix le 15 septembre, le total du mois
  de septembre (`sensor.luminus_cout_total_mois`) sera la somme des 14
  premiers jours à l'ancien prix + les jours suivants au nouveau prix — pas
  le nouveau prix appliqué à tout le mois.

Seule limite : les coûts fixes journaliers (`sensor.luminus_cout_fixe_journalier`,
qui inclut la redevance Luminus et le terme fixe GRD) ne sont pas
rétroactivement recalculés au prorata exact si tu changes leur valeur en
cours de mois — l'écart est généralement minime (ce sont de petits montants
forfaitaires annuels).

### Programmer un changement de prix à l'avance (recommandé)

Pour ne jamais oublier une indexation Luminus (elle doit légalement être
annoncée avec un préavis d'au moins 1 mois pour un contrat fixe), encode-la
dès que tu reçois le courrier :

1. `input_number.luminus_prix_energie_ttc_prochain` → le nouveau prix (c€/kWh, TTC)
2. `input_datetime.luminus_prix_energie_date_effet` → la date d'entrée en vigueur (ex. 15/09)
3. `input_boolean.luminus_changement_prix_programme` → active-le (ON)

Le système vérifie chaque heure si la date est atteinte et bascule
`input_number.luminus_prix_energie_ttc` automatiquement ce jour-là — plus
besoin d'y penser le jour J.

### Si tu l'as quand même encodé en retard (ta question : changement le 15/09,
encodé le 25/09)

Dans ce cas précis, le mécanisme ci-dessus s'applique bien **à partir du
moment où tu l'actives** (donc à partir du 25/09), mais **ne corrige pas
tout seul** les 10 jours (15→24/09) déjà calculés et figés à l'ancien prix
— ni le système "programmé", ni aucun autre mécanisme automatique ne peut
deviner rétroactivement qu'une erreur a eu lieu.

Pour rattraper ces 10 jours :

1. Regarde dans l'historique de `sensor.luminus_conso_nette_jour` (ou les
   statistiques Énergie) le total de kWh nets entre le 15 et le 24/09.
2. Calcule l'écart de prix : (nouveau prix − ancien prix) en EUR/kWh sur
   `sensor.luminus_prix_energie_taxes_ttc` (divisé par 100, avant et
   après) — c'est ce taux-là qui bouge lors d'une indexation Luminus, pas
   le taux réseau.
3. Multiplie les deux : `kWh_nets_manqués × écart_prix` = montant en euros
   (positif si tu as sous-compté, négatif si tu as sur-compté).
4. Entre ce montant dans `input_number.luminus_correction_manuelle`.
5. Appuie sur `input_button.luminus_appliquer_correction_manuelle` : le
   montant est ajouté aux totaux mensuel/annuel, puis la correction se
   remet à 0.

Cet outil reste une **estimation de suivi**, pas ta facture officielle
(celle-ci est calculée par Luminus sur base des index réels) — mais il
permet de garder tes totaux HA cohérents avec la réalité même en cas
d'oubli.

## Exemple de carte Lovelace

```yaml
type: entities
title: Électricité - Luminus
entities:
  - entity: sensor.luminus_conso_jour
    name: Prélèvement du jour
  - entity: sensor.luminus_injection_jour
    name: Injection du jour
  - entity: sensor.luminus_conso_nette_jour
    name: Solde net du jour
  - entity: sensor.luminus_prix_kwh_ttc
    name: Prix actuel (indicatif, TTC)
  - entity: sensor.luminus_cout_total_jour
    name: Coût du jour
  - entity: sensor.luminus_cout_total_mois
    name: Coût du mois (estimé)
  - entity: sensor.luminus_cout_total_annee
    name: Coût de l'année (estimé)
```

## Mise à jour des tarifs

- **Luminus** (prix énergie, redevance fixe, coûts énergie verte) : nouvelle
  fiche tarifaire sur [My Luminus](https://my.luminus.be) en cas
  d'indexation (préavis d'au moins 1 mois pour un contrat fixe), ou plus
  fiable : ton prochain décompte annuel.
- **ELIA + ORES** (`ores_cout_reseau_variable`, `ores_terme_fixe_grd`) :
  recalcule la formule de la section "Vérification contre un vrai
  décompte" à chaque nouveau décompte annuel Luminus — c'est la source la
  plus fiable, plus fiable que les fiches tarifaires génériques.
- **Taxes régionales/fédérales** : revues généralement en janvier par le SPF
  Finances / la Région wallonne, mais vérifie aussi ton décompte annuel (la
  réforme des accises 2025 a changé ce taux en cours d'année, en dehors du
  cycle habituel de janvier).

## Notes de version (bugs corrigés après usage réel)

- **2.1.0 - saut de compteur compté comme consommation.** Début
  décembre 2026, environ 21 700 kWh prélevés et 16 700 kWh injectés
  fantômes ont été comptés en 4 jours (soit ~4 460 € de "coût du mois"),
  probablement après un redémarrage du lecteur P1 : l'utility_meter
  source compte alors tout l'index comme consommation du jour, et la
  2.0.0 le reprenait tel quel. La 2.1.0 ignore et signale tout saut
  physiquement impossible (voir "Sauts impossibles"), et le nouveau
  service `corriger_mois_en_cours` permet de remettre le mois d'aplomb.
- **2.0.0 - réécriture du cœur, avec tests.** Les trois bugs trouvés en
  production (résumé de mois jamais renvoyé, entity_id trop longs,
  clôture de minuit qui ne tournait pas) avaient la même cause : le code
  n'avait jamais été exécuté dans un vrai Home Assistant avant
  publication. Il l'est maintenant à chaque modification (voir "Tests"
  plus haut). Corrigé au passage :
  - le rattrapage de la 1.3.x pouvait compter une journée **deux fois**
    quand Home Assistant était arrêté à minuit (les `utility_meter` ne se
    remettent pas à zéro pendant l'arrêt, leur `last_period` était donc
    celui d'un jour déjà compté) ; et une clôture lancée deux fois
    recomptait la journée. Le comptage par relevés successifs supprime
    les deux cas ;
  - un capteur source indisponible à 00:00:30 faisait perdre la journée ;
  - le bouton "correction année seule" n'avait plus aucun effet depuis
    la 1.3.0, et "mois seul" modifiait aussi l'année ;
  - changer les capteurs sources via **Configurer** n'était pris en
    compte qu'au redémarrage ;
  - l'ancienneté du contrat (remise fidélité) et le mois en cours
    utilisaient la date système au lieu du fuseau de Home Assistant ;
  - un prix programmé pouvait s'appliquer avant la clôture de la veille ;
  - la liste complète des mois était réécrite en base de données à
    chaque kWh (attributs désormais exclus de l'enregistreur).

  Mise à jour : rien à faire, les données existantes sont reprises
  telles quelles. Nouveau : `sensor.luminus_net_cumule_periode` et le
  service `definir_cumul_periode`. Version minimale de Home Assistant :
  2026.2.
- **1.3.1 - clôture quotidienne qui ne tournait jamais.** Les callbacks
  passés à `async_track_time_change`, `async_track_time_interval` et
  `async_track_state_change_event` étaient des `lambda` simples
  appelant `hass.async_create_task(...)`. Home Assistant ne sait pas
  qu'un `lambda` non-`async` est sûr à exécuter dans la boucle
  d'événements : il l'exécute dans l'executor (un thread), où
  `hass.async_create_task` n'est pas autorisé - HA le signale dans le
  journal ("calls hass.async_create_task from a thread other than the
  event loop") mais la tâche plantée silencieusement. Résultat :
  `_async_daily_closeout` ne s'exécutait jamais, `derniere_cloture`
  restait vide, le mois ne changeait jamais tout seul, et le
  rattrapage au démarrage (1.3.0) ne se déclenchait pas non plus
  puisqu'un `derniere_cloture` vide était interprété comme "première
  utilisation, rien à rattraper". Corrigé en passant directement des
  fonctions `async def` aux trois `async_track_*` (HA les détecte et
  les planifie lui-même, en toute sécurité) et en détectant aussi le
  cas "jamais clôturé malgré un mois déjà périmé" dans le rattrapage.
  **Si tu étais sur 1.3.0 avec ce blocage**, le rattrapage au démarrage
  ne récupère qu'un seul jour : importe manuellement les jours/mois
  perdus avant de mettre à jour, pour qu'ils ne soient pas écrasés par
  un archivage automatique avec des données incomplètes (une saisie
  manuelle n'est jamais écrasée).
- **1.3.0 - entity_id trop longs.** Les versions antérieures tentaient de
  fixer les entity_id courts (`number.luminus_<clé>`, etc.) via
  `_attr_suggested_object_id`, qui n'a **aucun effet réel** sur l'entity_id
  généré par Home Assistant (`suggested_object_id` est une propriété
  calculée à partir du nom, pas un attribut qu'on peut surcharger ainsi).
  Résultat : les entités étaient créées avec des entity_id longs
  (`number.luminus_comfy_electricite_...`), que le code ne retrouvait pas
  (ex. le suivi du changement de prix programmé, ou n'importe quel
  `get_number`/`get_switch_on`/`get_date`). Corrigé en fixant directement
  `self.entity_id` à la création. **Si tu as installé une version
  antérieure**, tes entités existantes ont déjà leur entity_id long figé
  dans le registre (HA ne les renomme jamais tout seul) : renomme-les à la
  main (Paramètres → Appareils et services → Entités) vers le format
  `<plateforme>.luminus_<clé>` listé dans ce README, ou supprime/recrée
  l'intégration. Une intégration fraîchement installée avec 1.3.0+ n'a pas
  ce problème.
- **1.3.0 - `sensor.luminus_cout_total_annee` désynchronisé de
  l'historique.** Ce capteur et l'attribut `total_annee` de
  `sensor.luminus_historique_mensuel` utilisent maintenant exactement le
  même calcul (dérivé de l'historique mensuel, pas de l'accumulateur brut
  depuis l'installation).
- **1.3.0 - rattrapage d'une clôture quotidienne manquée.** Si Home
  Assistant était éteint (ou l'intégration en cours de rechargement) pile
  au passage de minuit, ce jour-là n'était jamais crédité aux
  accumulateurs - perdu définitivement, sans message d'erreur. Un
  rattrapage automatique au démarrage détecte ce cas et relance la
  clôture pour le jour manqué le plus récent (un seul jour rattrapable :
  les capteurs sources ne gardent qu'un cycle précédent en mémoire). Un
  trou déjà survenu **avant** cette version doit être corrigé à la main
  via les boutons de correction manuelle. (Mécanisme remplacé en 2.0.0.)

Dans tous les cas, il suffit de mettre à jour les `input_number`
correspondants depuis l'interface Home Assistant — aucune modification de
YAML n'est nécessaire.
