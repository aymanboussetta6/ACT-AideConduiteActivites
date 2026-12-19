# Modules ERP Télécom

| Ordre | Module | Rôle | Statut |
|---|---|---|---|
| 1 | `telecom_core` | Socle : groupes, journal d'audit, workflow, numérotation, types d'activités | ✅ livré |
| 2 | `telecom_agency` | Agences, centres de coûts, hiérarchie, visibilité par agence | à développer (phase 2) |
| 3 | `telecom_crm` | Opérateurs, contrats, BPU, opportunités, devis | à développer (phases 3 et continue) |
| 4 | `telecom_project` | Affaires, commandes, budgets, sites, interventions | à développer (phase 3) |
| 5 | `telecom_production` | Déclarations de production, validation, rejets | à développer (phase 4) |
| 6 | `telecom_timesheet` | Pointage, validation, coûts horaires historisés | à développer (phase 5) |
| 7 | `telecom_purchase` | Achats et sous-traitance par affaire | à développer (phase 5) |
| 8 | `telecom_billing` | Facturation de la production, export comptable | à développer (phase 6) |
| 9 | `telecom_cost_control` | Budgets, coûts, marges, écarts, alertes | à développer (phase 6) |
| 10 | `telecom_document` | DOE, photos, plans, justificatifs, versions | à développer (phase 4) |
| 11 | `telecom_exchange` | Imports / exports FMAPP, COS, ACT, comptabilité | à développer (phase 7) |
| 12 | `telecom_dashboard` | Tableaux de bord direction, DAF, opérations, responsables d'affaires | à développer (phase 6) |

Conventions : version `20.0.x.y.z`, code en anglais, libellés et messages en français, droits dans
`security/ir.access.csv` (format Odoo 20), tests dans `tests/` étiquetés `telecom`, un module de test
`tests/addons/test_<module>` lorsqu'un modèle factice est nécessaire.
