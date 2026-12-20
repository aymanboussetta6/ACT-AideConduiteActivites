# Feuille de route – ERP Télécom 2027

Ordre de développement retenu : **la production et sa rentabilité d'abord**, le CRM ensuite (cahier des
charges § 10). Chaque phase se termine par une démonstration, des tests verts et une validation fonctionnelle
avant de passer à la suivante.

| Phase | Contenu | Modules | Entrées métier nécessaires | Statut |
|---|---|---|---|---|
| 1. Audit et architecture | Environnement, arborescence, documents d'architecture, Docker, socle, premiers tests | `telecom_core` | – | ✅ terminé |
| 2. Socle organisationnel | Agences, centres de coûts, plan analytique, profils et visibilité par agence, utilisateurs | `telecom_agency` | organigramme, liste des agences et centres de coûts, liste des collaborateurs (anonymisée pour les tests) | ✅ terminé (données réelles à saisir) |
| 3. Affaires et commandes | Affaires (numérotation NGT-AAAA-NNNN), commandes, budgets, sites, interventions ; BPU et prestations (référentiel minimal) | `telecom_project`, partie référentielle de `telecom_crm` | BPU Orange / Free, exemple de commande opérateur, exemple de suivi d'affaire | ✅ terminé (BPU réels à saisir ; import à faire quand les formats seront connus) |
| 4. Production | Déclarations, lignes, techniciens, contrôle, validation, rejets, justificatifs, saisie smartphone | `telecom_production`, `telecom_document` | exemples de déclarations, règles de contrôle, DOE / photos types | ✅ terminé (types de justificatifs requis à décider ; saisie smartphone : interface web standard, ergonomie mobile à valider sur le terrain) |
| 5. Pointage et achats | Heures (début, fin, pauses, déplacements), validation, coûts horaires historisés, achats et sous-traitance par affaire | `telecom_timesheet`, `telecom_purchase` | exemple de pointage, règles RH (heures sup.), coûts horaires chargés | ✅ terminé (D1 appliquée par défaut ; heures sup. sur la référence hebdomadaire de 35 h, règles RH détaillées et coûts chargés réels à fournir ; déplacements à préciser) |
| 6. Finance et contrôle de gestion | Facturation de la production éligible, export comptable, budgets, marges, alertes, tableaux de bord | `telecom_billing`, `telecom_cost_control`, `telecom_dashboard` | exemple de facture client, format d'import du logiciel comptable, plan de comptes | ✅ terminé (facturation et export FEC en place ; D4 facturation électronique, D18 avoir / refacturation, D19 formule de marge prévisionnelle, D20 format comptable réel à trancher ; trésorerie quand les relevés bancaires seront importés) |
| 7. Imports / exports | Moteur d'échange ; connecteurs FMAPP, COS, ACT, comptabilité | `telecom_exchange` | **5 à 10 fichiers réels anonymisés par outil**, cas normaux et anomalies | 🟡 moteur terminé et testé (connecteur fictif) ; connecteurs FMAPP, COS, ACT, comptabilité créés « en attente de fichiers réels », mappings à faire à réception des fichiers |
| 8. Recette et mise en production | Tests de bout en bout (dont scénario NGT-2027-0001), sécurité, performance, reprise de données, formation, supervision | tous | jeu de données de reprise, planning de bascule | 🟡 recette technique terminée (14 critères, sécurité, performance sur 1 000 affaires, sauvegarde / restauration, mise à jour) ; outils de reprise, supervision, plan de bascule et manuels livrés. **Reste** : serveur de production, reprise sur fichiers réels, recette utilisateurs en préproduction, formation, bascule (décisions D22, D23) |
| (en continu) CRM et développement commercial | Opportunités, devis, contrats | `telecom_crm` | pipeline commercial actuel | priorité 2 |

Les connecteurs ne sont **jamais** développés sur des formats supposés : la phase 7 démarre outil par outil,
dès que les fichiers d'exemple réels sont disponibles (`integrations/<outil>/README.md`). Elle peut donc
commencer en parallèle des phases 3 à 6 si les fichiers arrivent tôt.

## Définition de « terminé » pour un module

1. Besoin métier écrit (règles de gestion avec identifiant dans `BUSINESS_RULES.md`).
2. Modèles, vues, menus, droits (`ir.access.csv`), données de configuration.
3. Tests automatisés (`scripts/run_tests.sh` vert) couvrant les règles de gestion et les droits.
4. Installation et mise à jour vérifiées sur une base neuve et sur une base existante.
5. Documentation à jour (schéma, règles, manuel utilisateur) et `PROJECT_STATUS.md` mis à jour.
6. Revue de la pull request avant fusion dans `develop`.
