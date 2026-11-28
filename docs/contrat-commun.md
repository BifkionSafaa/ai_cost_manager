# Contrat commun

Safaa Bifkioun et Rachida Amourak. Figé le 28 novembre 2026.

Cette page est la référence des noms. Un nom qui figure ici ne change plus sans un accord des deux, puis une mise à jour de cette page dans le même commit que le code.

Les noms techniques sont en ASCII : lettres sans accent, chiffres et `_`. Les libellés affichés à l'écran peuvent garder les accents.

## DocTypes

| Nom du DocType | Rôle | État |
|---|---|---|
| Ressource GPU | GPU ou CPU, avec son coût horaire et son tarif de base | créé |
| Releve de Consommation | Une ligne d'usage : projet, ressource, heures, coûts | créé, champs métier à ajouter |
| Project | Projet ERPNext déjà existant. On ne le recrée pas | champs budget ajoutés |
| Customer | Client ERPNext déjà existant | natif |
| Sales Invoice | Facture de vente ERPNext déjà existante | native, utilisée plus tard |

## Ressource GPU

Le nom du document est le champ `nom` (exemple : `GPU T4`). C'est cette valeur que le CSV et l'API mettent dans `ressource`.

| Champ | Type | Obligatoire | Valeurs |
|---|---|---|---|
| nom | Data | oui | unique |
| type | Select | oui | `CPU`, `T4`, `A100` |
| fournisseur | Data | non | texte libre, exemple `AWS` |
| cout_horaire | Currency | oui | coût interne par heure |
| tarif_base | Currency | oui | prix de vente par heure, utilisé s'il n'existe pas de grille |

## Project

Ce sont les vrais noms enregistrés. Frappe a ajouté le préfixe `custom_`. On ne les renomme pas.

| Champ | Type | Rôle | Valeurs |
|---|---|---|---|
| custom_budget_gpu | Tab Break | onglet Budget GPU | pas une valeur à saisir |
| custom_budget_mensuel | Currency | budget du mois | saisi |
| custom_cout_consomme_du_mois | Currency | somme des `cout_reel` du mois | saisi en phase 0, calculé ensuite |
| custom_statut_du_budget | Select | état du budget | `Dans le budget`, `A surveiller`, `Depasse` |

Le lien vers le client est le champ natif `customer` de Project. On n'ajoute pas un second champ client.

Les seuils d'alerte, plus tard, sont 80 % puis 100 % de `custom_budget_mensuel`.

## Releve de Consommation

Série de nommage : `REL-.####`.

| Champ | Type | Qui le remplit | Règle |
|---|---|---|---|
| projet | Link vers Project | CSV, API ou saisie | nom du document Project, exemple `PROJ-0001` |
| ressource | Link vers Ressource GPU | CSV, API ou saisie | valeur de `nom`, exemple `GPU T4` |
| date | Date | CSV, API ou saisie | jour de la consommation, format `YYYY-MM-DD` |
| heures | Float | CSV, API ou saisie | durée en heures, supérieure à 0 |
| source | Select | selon l'origine | `Manuel`, `CSV`, `API` |
| prix_applique | Currency | calcul | grille client + ressource, sinon `tarif_base` |
| cout_reel | Currency | calcul | `heures * cout_horaire` |
| montant_facturable | Currency | calcul | `heures * prix_applique` |
| marge | Currency | calcul | `montant_facturable - cout_reel` |
| taux_marge | Percent | calcul | `marge / montant_facturable * 100`, ou 0 si le montant est 0 |
| statut | Select | workflow | `Brouillon`, `Validé`, `Facturé` |

Valeur initiale de `statut` : `Brouillon`. Valeur initiale de `source` en saisie manuelle : `Manuel`.

Dès que `statut` vaut `Validé` ou `Facturé`, `prix_applique` ne change plus, même si la grille ou le tarif de base change ensuite. `Facturé` ne revient pas à `Validé` ni à `Brouillon`.

`cout_reel`, `montant_facturable`, `marge` et `taux_marge` sont stockés sur la ligne. Les rapports lisent ces champs. Ils ne refont pas le calcul.

## Statuts

Ordre unique :

1. `Brouillon`
2. `Validé`
3. `Facturé`

Le workflow de Rachida utilise le champ `statut` comme champ d'état. On n'ajoute pas un second champ `workflow_state`.

## Colonnes du CSV

Une ligne du fichier crée un Releve de Consommation. L'en-tête est exactement :

```text
projet,ressource,date,heures
```

Exemple :

```text
projet,ressource,date,heures
PROJ-0001,GPU T4,2026-11-28,4.5
```

Règles :

- séparateur virgule, encodage UTF-8, première ligne = en-tête ;
- `projet` et `ressource` doivent déjà exister ;
- `date` au format `YYYY-MM-DD` ;
- `heures` avec un point décimal, pas une virgule ;
- pas de colonnes de coût dans le fichier : le calcul les remplit ;
- `source` est absente du fichier et vaut `CSV` ;
- `statut` est absent du fichier et vaut `Brouillon`.

## API

Méthode : `ai_cost_manager.api.receive_usage`

URL : `/api/method/ai_cost_manager.api.receive_usage`

Corps JSON :

```json
{
  "projet": "PROJ-0001",
  "ressource": "GPU T4",
  "date": "2026-11-28",
  "heures": 4.5
}
```

`source` n'est pas envoyé : la méthode le force à `API`. `statut` démarre à `Brouillon`.

Réponse dans `message` :

```json
{
  "name": "REL-0001",
  "statut": "Brouillon",
  "cout_reel": 2.25,
  "prix_applique": 0.8,
  "montant_facturable": 3.6,
  "marge": 1.35,
  "taux_marge": 37.5
}
```

Si `projet` ou `ressource` est inconnu, ou si `heures` est absent ou inférieur ou égal à 0, la méthode refuse la ligne et n'en crée pas.

## Étiquette des métriques

L'étiquette Prometheus et l'étiquette des conteneurs s'appellent `projet`.

Sa valeur est le nom du document Project, le même texte que la colonne CSV `projet` et que le champ JSON `projet`.

Exemple : `projet="PROJ-0001"`.

On n'utilise pas `project`, `projet_ia` ni le titre affiché du projet.

## Noms réservés

Ces champs n'existent pas encore. Leurs noms sont déjà pris :

| Futur DocType | Champ | Type |
|---|---|---|
| Grille Tarifaire | client | Link vers Customer |
| Grille Tarifaire | ressource | Link vers Ressource GPU |
| Grille Tarifaire | prix_horaire | Currency |

S'il existe une grille pour le couple client du projet + ressource, `prix_applique` vient de `prix_horaire`. Sinon il vient de `tarif_base`.
