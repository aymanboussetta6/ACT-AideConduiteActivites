# Recette – ERP Télécom 2027 (phase 8)

Date : 20/12/2026 · Version : 0.8.0 · Données : **uniquement fictives** (aucune donnée client réelle).

La recette technique ci-dessous est automatisée et rejouée à chaque `scripts/run_tests.sh`. La **recette
utilisateurs** (scénarios réels, par agence et par métier, en préproduction) reste à faire avec les utilisateurs
clés avant la mise en production (`docs/deployment/MISE_EN_PRODUCTION.md`).

## 1. Critères d'acceptation du cahier des charges (§ 6)

Le test de bout en bout `test_telecom_acceptance/tests/test_acceptance.py::test_end_to_end_chain` enchaîne les
critères 1 à 13 sur une même affaire, avec un utilisateur de chaque profil (direction des opérations, responsable
d'affaires, technicien, finance, direction générale, utilisateurs d'une autre agence).

| # | Test | Résultat obligatoire | Preuve automatisée | Résultat |
|---|---|---|---|---|
| 1 | Création client | Fiche centralisée | client unique (`res.partner`) partagé par affaires, commandes, factures ; reprise `REPRISE-TIERS` sans doublon (`test_reprise_in_procedure_order`) | ✅ |
| 2 | Création affaire | Numéro automatique | numéro `NGT-AAAA-NNNN` vérifié dans la recette ; `test_numbering`, `test_reference_is_generated_per_year` | ✅ |
| 3 | Affectation agence | Centre de coûts correct | centre de coûts d'une autre agence refusé ; centre unique proposé automatiquement ; analytique du centre sur les heures ; `test_cost_center_must_match_agency`, `test_cost_center_analytic_on_affair` | ✅ |
| 4 | Import BPU | Tarifs correctement intégrés | nouvelle version de BPU importée par un connecteur (prévisualisation : 1 ligne en erreur → import refusé ; fichier corrigé → prix intégrés, BPU activé) ; prix repris sur la commande | ✅ (connecteur fictif ; format réel des BPU opérateurs à recevoir) |
| 5 | Import commande | Pas de doublon | référence de commande client unique (création refusée) ; doublons détectés par le moteur d'échange (fichier et imports précédents) ; `test_client_order_ref_unique`, `test_preview_errors_then_import` | ✅ (règle et moteur ; format réel des commandes opérateurs à recevoir) |
| 6 | Déclaration production | Quantités valorisées | quantité × prix figé du BPU ; montant invisible pour le technicien | ✅ |
| 7 | Pointage technicien | Temps affecté | heures sur l'affaire et le centre de coûts, coût horaire de la période (−320 € pour 8 h à 40 €) ; validation de ses propres heures refusée | ✅ |
| 8 | Validation | Historique conservé | chaque transition dans le journal d'audit (utilisateur, ancien et nouvel état) ; journal non supprimable | ✅ |
| 9 | Rejet opérateur | Retour traité | rejet client motivé → correction par le technicien → nouvelle déclaration → acceptation → facturable ; compteur de rejets | ✅ |
| 10 | Facturation | Pas de double facturation | seconde facturation refusée ; remise en brouillon refusée (avoir obligatoire) ; `test_no_double_billing` | ✅ |
| 11 | Export comptable | Rapprochement correct | lot refusé si débit ≠ crédit ; export généré, rapproché ; pièce non réexportable ; `test_export_reconcile_and_no_double_export` | ✅ (format FEC ; format du logiciel comptable : D20) |
| 12 | Contrôle de gestion | Marge recalculée | marge recalculée après un nouvel achat (moteur centralisé) ; scénario NGT-2027-0001 : marge initiale 25 000, sur production acceptée 20 000, prévisionnelle sur coût réel 20 000, accepté non facturé 10 000 (`test_financial_scenario_ngt_2027_0001`) | ✅ |
| 13 | Droits utilisateurs | Accès correctement limités | technicien d'une autre agence sans accès ; finance d'une autre agence sans les factures ; direction des opérations et DG les voient ; technicien sans montants ; responsable d'affaires sans exports ni coûts horaires ; voir § 2 | ✅ |
| 14 | Sauvegarde | Restauration vérifiée | voir § 4 (base de 1 000 affaires) | ✅ |

## 2. Sécurité

Détail des mesures : `docs/deployment/SECURITE.md`.

| Contrôle | Résultat |
|---|---|
| Tous les modèles spécifiques (plus de 30) ont des droits par groupe ; aucun n'est ouvert au portail ou au public (`test_every_model_has_access_rules`, `test_no_model_open_to_everyone`) | ✅ |
| Le technicien ne lit aucun champ monétaire (prix, montants, coûts, marges) sur tous les modèles qu'il voit (`test_technician_sees_no_amounts`, avec contrôle positif sur le responsable d'affaires) | ✅ |
| Modèles sensibles (coûts horaires, exports, connecteurs, photographies, journaux) réservés (`test_sensitive_models_are_reserved`) | ✅ |
| Journal d'audit non modifiable et non supprimable, même par le superutilisateur | ✅ |
| Gestionnaire de bases `/web/database/*` et `/xmlrpc/2/db` : 403 (avant correction, `/xmlrpc/2/db` répondait avec une trace Python) | ✅ |
| Cookie de session `Secure; HttpOnly; SameSite=Lax` (avant correction : ni `Secure` ni `SameSite`) | ✅ |
| Version de Nginx masquée ; en-têtes de sécurité présents une seule fois | ✅ |
| Force brute : 6ᵉ échec → connexion bloquée 60 s (même avec le bon mot de passe) ; 12ᵉ requête rapide sur `/web/login` → 429, autres pages non affectées | ✅ |
| Mot de passe maître stocké haché (PBKDF2-SHA512), vérifié bon / mauvais (avant correction : en clair dans la configuration) | ✅ |
| Mots de passe de 12 caractères minimum, déconnexion après 12 h d'inactivité, paramètres appliqués par le déploiement | ✅ |

## 3. Performance

Jeu de données **fictif** généré par `scripts/perf/generate_volume.py` (SCALE=1), soit environ trois ans
d'activité à 10 M€ par an (le double de l'objectif 2027) : 1 000 affaires et commandes, 20 000 déclarations de production (60 000 lignes), 84 000 lignes
de temps, 3 000 commandes fournisseurs, 1 000 factures, 460 000 lignes d'audit ; base de 340 Mo. Génération :
13 min 20 s (environ 0,8 s par affaire, circuit complet). Serveur de test : conteneurs Docker, 2 workers.

Mesures `scripts/perf/measure.py` (cache vidé avant chaque mesure) :

| Opération | Temps | Requêtes SQL | Cible |
|---|---|---|---|
| Liste des affaires (80 lignes, indicateurs du moteur) | 1,17 s | 665 | 2 s |
| Fiche d'une affaire (tous les champs) | 0,26 s | 118 | 1 s |
| Moteur de marge sur les 1 000 affaires | 36,9 s | 8 039 | 60 s |
| Photographie quotidienne des marges (tâche planifiée, nuit) | 37,7 s | 8 058 | 120 s |
| Tableau de bord DG (marges par agence) | < 0,01 s | 2 | 2 s |
| Coûts consolidés par agence et nature | 0,03 s | 2 | 3 s |
| Production par mois et agence | 0,02 s | 3 | 2 s |
| Heures par semaine et employé | 0,05 s | 3 | 3 s |
| CA facturé par mois | 0,02 s | 2 | 2 s |
| Production à facturer (liste) | < 0,01 s | 2 | 1 s |
| Recherche d'une affaire par numéro | 0,02 s | 2 | 1 s |

Toutes les mesures sont dans les cibles. Point d'attention : la liste des affaires calcule les indicateurs ligne
par ligne (environ 8 requêtes par affaire) ; au-delà de quelques milliers d'affaires ouvertes, prévoir un calcul
groupé (optimisation non nécessaire aux volumes prévus).

## 4. Sauvegarde et restauration (critère 14)

Sur la base de 340 Mo ci-dessus :

| Étape | Durée | Résultat |
|---|---|---|
| `scripts/backup.sh` (base + pièces jointes + empreintes SHA-256) | 3 s | fichier de 14 Mo |
| `scripts/restore.sh --verify` (empreintes, restauration dans une base temporaire, contrôles) | 11 s | 106 modules, 459 971 lignes d'audit, archive des pièces jointes lisible |
| Restauration complète puis redémarrage | – | vérifiée en phase 1 et à chaque mise à jour |

## 5. Exploitation

| Contrôle | Résultat |
|---|---|
| `scripts/healthcheck.sh` sur l'instance de recette : 11 contrôles OK (code 0) ; Nginx arrêté → 2 alertes critiques (code 2) | ✅ |
| Rotation des journaux des conteneurs (5 × 50 Mo) appliquée | ✅ |
| Mise à jour réelle d'une instance de la phase 7 vers 0.8.0 : sauvegarde préalable, modules de sécurité installés, `telecom_crm` 20.0.1.0.1 et `telecom_exchange` 20.0.1.1.0, six connecteurs `REPRISE-*` créés en brouillon par la migration, paramètres de sécurité appliqués, mot de passe maître haché, contrôle de santé OK | ✅ |

## 6. Anomalies trouvées pendant la recette (corrigées)

| # | Anomalie | Gravité | Correction |
|---|---|---|---|
| A1 | Une nouvelle version de BPU prenait le nom « … (copy) » | mineure | nom conservé ; test ajouté |
| A2 | `/xmlrpc/2/db` répondait par une trace Python (gestionnaire de bases) | sécurité | bloqué dans Nginx (403) |
| A3 | Cookie de session sans `Secure` ni `SameSite` | sécurité | ajoutés par Nginx |
| A4 | Mot de passe maître en clair dans la configuration Odoo | sécurité | stocké haché |
| A5 | Pas de limitation des tentatives de connexion côté serveur web ; durée de session de 7 jours | sécurité | limitation Nginx, blocage Odoo, inactivité 12 h |
| A6 | Filtre de recherche d'un lien d'import non contrôlé (connecteur) | mineure | filtre validé à l'enregistrement, test ajouté |
| A7 | Modèle de reprise : Odoo 20 déduit « société » du n° de TVA (colonne inopérante) ; module d'échange installé avant le pointage et les achats (connecteur des coûts horaires absent) | mineure | colonne retirée ; dépendances corrigées |

## 7. Reste à faire avant la mise en production

* Recette utilisateurs en préproduction sur données réelles (après reprise), avec les utilisateurs clés.
* Formats réels : BPU et commandes opérateurs, FMAPP, COS, ACT, logiciel comptable (critères 4, 5 et 11 sur
  fichiers réels).
* Décisions D4, D20, D22, D23 et prérequis du serveur (`MISE_EN_PRODUCTION.md` § 1).
