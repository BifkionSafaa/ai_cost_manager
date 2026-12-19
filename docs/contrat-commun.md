# Contrat commun

Safaa Bifkioun et Rachida Amourak. Figé le 28 novembre 2026. Complété le 1er décembre 2026 (ajouts de Rachida, voir « Historique des modifications » en bas de page).

Cette page est la référence des noms. Un nom qui figure ici ne change plus sans un accord des deux, puis une mise à jour de cette page dans le même commit que le code.

Les noms techniques sont en ASCII : lettres sans accent, chiffres et `_`. Les libellés affichés à l'écran peuvent garder les accents.

## DocTypes

| Nom du DocType | Rôle | État |
|---|---|---|
| Ressource GPU | GPU ou CPU, avec son coût horaire et son tarif de base | créé |
| Releve de Consommation | Une ligne d'usage : projet, ressource, heures, coûts | créé, champs métier à ajouter |
| Grille Tarifaire | Prix horaire par ressource, avec exception possible par client | créé, avec tarif dégressif (EF-12) |
| Facturation Mensuelle | Regroupe les relevés validés d'un client sur une période | à créer en S3 |
| Facturation Mensuelle Ligne | Table enfant de Facturation Mensuelle : un lien vers un relevé | à créer en S3 |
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

Le cahier des charges écrit `tarif_base_horaire` : le nom retenu est `tarif_base`.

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

Quand le calcul du budget sera codé (EF-10), `custom_cout_consomme_du_mois` et `custom_statut_du_budget` passeront en lecture seule. Les valeurs du statut s'écrivent exactement comme ci-dessus dans le code Python, sinon Frappe refuse l'enregistrement.

Si un champ est ajouté au Project, il faut aussi l'ajouter à la liste `fixtures` de `hooks.py`, sinon l'autre personne ne le reçoit pas.

## Releve de Consommation

Série de nommage : `REL-.####`.

| Champ | Type | Qui le remplit | Règle |
|---|---|---|---|
| projet | Link vers Project | CSV, API ou saisie | nom du document Project, exemple `PROJ-0001` |
| ressource | Link vers Ressource GPU | CSV, API ou saisie | valeur de `nom`, exemple `GPU T4` |
| date | Date | CSV, API ou saisie | jour de la consommation, format `YYYY-MM-DD` |
| heures | Float | CSV, API ou saisie | durée en heures, supérieure à 0 |
| source | Select | selon l'origine | `Manuel`, `CSV`, `API` |
| reference_source | Data, pas unique, pas obligatoire | CSV, API | identifiant de la ligne dans sa source, voir la règle ci-dessous. Vide en saisie manuelle |
| prix_applique | Currency | calcul | grille client + ressource (avec remise au-delà du seuil, voir « Tarif dégressif »), sinon `tarif_base` |
| cout_reel | Currency | calcul | `heures * cout_horaire` |
| montant_facturable | Currency | calcul | `heures * prix_applique` |
| marge | Currency | calcul | `montant_facturable - cout_reel` |
| taux_marge | Percent | calcul | `marge / montant_facturable * 100`, ou 0 si le montant est 0 |
| statut | Select | workflow | `Brouillon`, `Validé`, `Facturé` |
| motif_rejet | Small Text | responsable IA | texte obligatoire quand le responsable rejette un relevé. Le relevé repasse alors à `Brouillon` |

Valeur initiale de `statut` : `Brouillon`. Valeur initiale de `source` en saisie manuelle : `Manuel`.

Dès que `statut` vaut `Validé` ou `Facturé`, `prix_applique` ne change plus, même si la grille ou le tarif de base change ensuite. `Facturé` ne revient pas à `Validé` ni à `Brouillon`.

`cout_reel`, `montant_facturable`, `marge` et `taux_marge` sont stockés sur la ligne. Les rapports lisent ces champs. Ils ne refont pas le calcul.

### Règle de `reference_source` (EF-04 et EF-17)

Le champ n'est pas unique dans Frappe : la case Unique reste décochée. En saisie manuelle il est vide, et plusieurs relevés manuels sans code doivent rester possibles. Avec la case Unique cochée, Frappe refuserait le deuxième relevé vide.

L'anti-doublon est donc dans le code, pas dans la base : l'import CSV et l'API vérifient seulement quand `reference_source` est remplie. Si une ligne arrive avec une `reference_source` qui existe déjà, elle est ignorée : aucun doublon n'est créé et l'erreur n'est pas bloquante. Rejouer le même fichier ou renvoyer le même relevé est donc sans risque.

| Origine | Valeur de `reference_source` |
|---|---|
| CSV avec la colonne `reference_source` renseignée | la valeur du fichier |
| CSV sans cette colonne | l'import la construit : `csv-<projet>-<ressource>-<date>-<heures>` |
| API avec `reference_source` dans le JSON | la valeur envoyée |
| API sans `reference_source` | aucune règle anti-doublon : le champ reste vide |
| Script Prometheus | `prom-<projet>-<ressource>-<AAAAMMJJHH>`, calculée sur une fenêtre horaire terminée |
| Saisie manuelle | vide |

## Statuts

Ordre unique :

1. `Brouillon`
2. `Validé`
3. `Facturé`

Le workflow de Rachida utilise le champ `statut` comme champ d'état. On n'ajoute pas un second champ `workflow_state`.

Le rejet n'est pas un statut : c'est la transition `Validé` vers `Brouillon` avec un `motif_rejet`.

## Grille Tarifaire

Le nom du document est un numéro de série généré par Frappe.

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| client | Link vers Customer | non | vide = grille générale pour la ressource |
| ressource | Link vers Ressource GPU | oui | valeur de `nom` de la ressource |
| prix_horaire | Currency | oui | supérieur à 0 |
| seuil_heures | Float | non | heures du mois à partir desquelles la remise s'applique, voir « Tarif dégressif » |
| remise_pct | Percent | non | remise de 0 à 100, voir « Tarif dégressif » |

Règles contrôlées dans `validate()` :

- une seule ligne par couple client + ressource ;
- un client vide compte comme une grille générale, donc une seule par ressource ;
- `seuil_heures` n'est pas négatif, `remise_pct` est entre 0 et 100, et une remise demande un seuil supérieur à 0.

S'il existe une grille pour le couple client du projet + ressource, `prix_applique` vient de `prix_horaire`. Sinon il vient de `tarif_base`. Décision du 1er décembre 2026 : une grille générale (sans client) n'est pas utilisée dans le calcul pour l'instant. La règle ne s'étend pas.

### Tarif dégressif (EF-12)

La Grille Tarifaire a deux champs en plus : `seuil_heures` (Float) et `remise_pct` (Percent, 0 à 100). La remise ne s'applique qu'aux heures au-delà du seuil. Le seuil se compte par mois, pour un même client et une même ressource. Sans ligne de grille (ou sans seuil), pas de remise.

`prix_applique` d'un relevé est le prix moyen des heures du relevé : heures jusqu'au seuil au prix de la grille, heures suivantes au prix remisé. `montant_facturable = heures * prix_applique` reste vrai.

## Facturation Mensuelle

DocType à créer en semaine 3. Série de nommage proposée : `FM-.####`.

| Champ | Type | Règle |
|---|---|---|
| client | Link vers Customer | obligatoire |
| periode_debut | Date | obligatoire |
| periode_fin | Date | obligatoire, après `periode_debut` |
| lignes | Table vers Facturation Mensuelle Ligne | relevés regroupés, tous au statut `Validé` |
| total_heures | Float | calculé |
| total_cout | Currency | somme des `cout_reel` |
| total_facturable | Currency | somme des `montant_facturable` |
| facture_vente | Link vers Sales Invoice | lecture seule, rempli à la génération de la facture |

Table enfant **Facturation Mensuelle Ligne** :

| Champ | Type | Règle |
|---|---|---|
| releve | Link vers Releve de Consommation | obligatoire |

Quand la facture est générée, les relevés liés passent au statut `Facturé`.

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

Une cinquième colonne `reference_source` est possible. Elle est facultative : un fichier sans cette colonne reste valide.

```text
projet,ressource,date,heures,reference_source
PROJ-0001,GPU T4,2026-11-28,4.5,csv-00001
```

Règles :

- séparateur virgule, encodage UTF-8, première ligne = en-tête ;
- `projet` et `ressource` doivent déjà exister ;
- `date` au format `YYYY-MM-DD` ;
- `heures` avec un point décimal, pas une virgule ;
- pas de colonnes de coût dans le fichier : le calcul les remplit ;
- `source` est absente du fichier et vaut `CSV` ;
- `statut` est absent du fichier et vaut `Brouillon` ;
- une ligne dont la `reference_source` existe déjà est ignorée (voir la règle du Releve de Consommation).

L'import se fait depuis la liste des Releve de Consommation, bouton « Importer un CSV » (méthode `ai_cost_manager.import_csv.importer_fichier`). Le script `importer_csv(chemin)` reste disponible pour les tests avec `bench execute`.

## API

Méthode : `ai_cost_manager.api.receive_usage`

URL : `/api/method/ai_cost_manager.api.receive_usage`

Corps JSON :

```json
{
  "projet": "PROJ-0001",
  "ressource": "GPU T4",
  "date": "2026-11-28",
  "heures": 4.5,
  "reference_source": "prom-PROJ-0001-GPU T4-2026112810"
}
```

`reference_source` est facultatif. `source` n'est pas envoyé : la méthode le force à `API`. `statut` démarre à `Brouillon`.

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

Si la `reference_source` existe déjà, la méthode ne crée rien. Elle renvoie le relevé existant avec en plus `"doublon": true`.

## Étiquette des métriques

L'étiquette Prometheus et l'étiquette des conteneurs s'appellent `projet`.

Sa valeur est le nom du document Project, le même texte que la colonne CSV `projet` et que le champ JSON `projet`.

Exemple : `projet="PROJ-0001"`.

On n'utilise pas `project`, `projet_ia` ni le titre affiché du projet.

### Métrique de l'exporter simulé (V3)

- Nom : `gpu_heures`
- Type : gauge (valeur instantanée, déjà en heures)
- Étiquette : `projet` seulement (pas de `ressource`)
- Ressource par défaut dans le script de collecte : `CPU`
- `reference_source` en fenêtres de 5 minutes : `prom-<projet>-<ressource>-AAAAMMJJHHMM`
  (en fenêtres horaires : `prom-<projet>-<ressource>-AAAAMMJJHH`)

### Métrique cAdvisor (V4)

- Nom : `container_cpu_usage_seconds_total`
- Type : compteur (en secondes, à convertir en heures avec `increase()` puis `/ 3600`)
- Étiquette de projet : `container_label_projet` (étiquette Docker `projet` sur le conteneur)
- Ressource : `CPU`

Le script de collecte doit supporter les deux types (gauge et compteur), par exemple avec une variable `TYPE_METRIQUE=jauge|compteur`.


## Historique des modifications

| Date | Auteur | Modification |
|---|---|---|
| 28 novembre 2026 | Safaa | Version figée |
| 1er décembre 2026 | Rachida | Ajout de `reference_source` et `motif_rejet` au Releve de Consommation, de la colonne CSV et du champ API `reference_source` (facultatifs), des règles anti-doublon, de la section Grille Tarifaire (champs réels, unicité), des noms réservés `seuil_heures` et `remise_pct`, des DocTypes Facturation Mensuelle et Facturation Mensuelle Ligne. Rappels sur les fixtures et la lecture seule des champs calculés du Project |
| 1er décembre 2026 | Rachida et Safaa | Contrat accepté. `reference_source` : pas unique, pas obligatoire, anti-doublon dans le code. Grille sans client : pas étendue pour l'instant. Remise : seulement au-delà du seuil, à figer en S4 |
| 16 décembre 2026 | Rachida | Import CSV depuis le Desk : bouton « Importer un CSV » dans la liste des Releve de Consommation (EF-04) |
| 16 décembre 2026 | Rachida | Tarif dégressif (EF-12) : champs `seuil_heures` et `remise_pct` dans la Grille Tarifaire, remise seulement sur les heures au-delà du seuil, seuil par mois, client et ressource. `prix_applique` devient le prix moyen du relevé |
| 16 décembre 2026 | Rachida | Print Format « Facture detaillee GPU » sur Sales Invoice (EF-14) : regroupement des lignes par projet, sous-total par projet, totaux généraux |
| 17 décembre 2026 | Rachida | Prometheus dans Docker Compose et script de collecte (EF-18) : métrique `gpu_heures` (gauge), ressource par défaut `CPU`, reference_source en mode 5 min |
| 17 décembre 2026 | Rachida | Prometheus : réseau Docker configurable via `DEV_NETWORK`, métrique `gpu_heures` (gauge, étiquette `projet`, ressource par défaut `CPU`), `reference_source` en mode 5 min |
| 19 décembre 2026 | Rachida | V4 : cAdvisor + conteneurs étiquetés (`--label projet=PROJ-XXXX`), mode compteur dans le script de collecte (`TYPE_METRIQUE=compteur`, `ETIQUETTE_PROJET=container_label_projet`, `increase()` + `/3600`), entraînement scikit-learn (`entrainement_demo.py`) |