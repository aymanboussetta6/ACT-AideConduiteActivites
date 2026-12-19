# Règles de gestion – ERP Télécom 2027

Chaque règle a un identifiant, le module qui la porte et le test qui la prouve. Une règle n'est « en place »
que si son test passe.

| ID | Règle | Module | Mécanisme | Statut |
|---|---|---|---|---|
| RG-01 | Une commande client est rattachée à un client et à une affaire | `telecom_project` | champ requis à la confirmation de `sale.order` | 🟡 |
| RG-02 | Chaque affaire appartient à une agence et à un centre de coûts (le centre appartient à l'agence) | `telecom_agency` + `telecom_project` | `telecom.agency.mixin` : cohérence centre ∈ agence ✅ ; champs requis sur l'affaire 🟡 | ✅ mécanisme testé |
| RG-03 | Chaque site est rattaché à une affaire | `telecom_project` | champ requis | 🟡 |
| RG-04 | Chaque intervention a une équipe ou un technicien responsable | `telecom_project` | contrainte | 🟡 |
| RG-05 | Chaque déclaration de production est traçable (qui, quand, quoi, chaque changement d'état) | `telecom_core` + `telecom_production` | `telecom.workflow.mixin` + journal d'audit | ✅ socle testé |
| RG-06 | Les heures sont rattachées à une affaire et, si nécessaire, à un site et une intervention | `telecom_timesheet` | champs + contraintes selon l'activité | 🟡 |
| RG-07 | Les coûts sont affectés automatiquement au bon centre de coûts | `telecom_cost_control` | analytique dérivée de l'affaire | 🟡 |
| RG-08 | Une production rejetée ne peut pas être facturée | `telecom_billing` | seules les lignes à l'état « éligible à facturation » sont facturables | 🟡 |
| RG-09 | Une production déjà facturée ne peut pas être facturée une seconde fois | `telecom_core` + `telecom_billing` | état « facturé » verrouillé sans transition sortante ✅ ; lien unique ligne de production ↔ ligne de facture 🟡 | ✅ socle testé |
| RG-10 | Toute modification financière ou opérationnelle importante est historisée | `telecom_core` | `telecom.audit.mixin`, journal inaltérable | ✅ testé |
| RG-11 | L'état d'un document ne change que par les actions du workflow, selon des transitions déclarées | `telecom_core` | `telecom.workflow.mixin` | ✅ testé |
| RG-12 | Un document verrouillé (facturé, annulé…) n'est plus modifiable ni supprimable | `telecom_core` | `_telecom_locked_states` | ✅ testé |
| RG-13 | Numérotation automatique, unique, annuelle (ex. NGT-2027-0001) | `telecom_core` | `telecom.reference.mixin` + `ir.sequence` à plages annuelles | ✅ testé |
| RG-14 | Une ligne de temps ne peut pas être validée deux fois | `telecom_timesheet` | workflow (validé = verrouillé) | 🟡 |
| RG-15 | Une correction d'heures laisse une trace | `telecom_timesheet` | audit + contre-ligne | 🟡 |
| RG-16 | Les heures supplémentaires sont identifiées | `telecom_timesheet` | calcul par jour / semaine selon règles RH à fournir | 🟡 |
| RG-17 | Le coût horaire est historisé : un ancien pointage n'est jamais revalorisé au tarif actuel | `telecom_timesheet` | `telecom.employee.cost` par période + coût figé sur la ligne | 🟡 |
| RG-18 | Aucune donnée externe intégrée sans contrôle (prévisualisation, doublons, rapport d'erreurs, validation) | `telecom_exchange` | lots d'import transactionnels | 🟡 |
| RG-19 | Aucune double écriture comptable : Odoo exporte, le logiciel comptable reste la référence | `telecom_billing` | statut d'export par facture, rapprochement | 🟡 |
| RG-20 | Une marge calculée sur des données incomplètes affiche ses limites | `telecom_cost_control` | indicateur de complétude (pointages non validés, achats non reçus…) | 🟡 |
| RG-21 | Le journal d'audit ne peut être ni modifié ni supprimé | `telecom_core` | `write`/`unlink` refusés | ✅ testé |
| RG-22 | Chaque utilisateur ne voit que les données de ses agences (une direction autorisée couvre ses agences) ; la direction générale voit tout | `telecom_core` + `telecom_agency` | groupes + lignes `ir.access` `child_of user.telecom_agency_ids` (testé sur un document factice) ; à poser sur chaque modèle métier | ✅ mécanisme testé |
| RG-23 | Un utilisateur ne peut ni créer un document dans une agence non autorisée, ni y déplacer un document | `telecom_agency` | contrôle des droits après écriture dans `telecom.agency.mixin` | ✅ testé |
| RG-24 | Un retrait ou un ajout d'autorisation, ou un changement de rattachement d'agence, s'applique immédiatement | `telecom_agency` | invalidation du cache des droits | ✅ testé |
| RG-25 | Chaque centre de coûts a un compte analytique dédié, tenu à jour automatiquement | `telecom_agency` | création et synchronisation automatiques | ✅ testé |
| RG-26 | Un intérimaire ou un sous-traitant est rattaché à son entreprise d'origine | `telecom_agency` | contrainte sur l'employé | ✅ testé |

Cas à prévoir : un client peut valider une production **hors échange de fichiers** ; la preuve (courriel, PV,
capture) est alors jointe et la validation saisie manuellement, avec le même historique (RG-05).

## Scénario financier de recette (affaire fictive NGT-2027-0001)

| Donnée saisie ou importée | Montant |
|---|---|
| Commande client | 100 000 € |
| Budget de coûts | 75 000 € |
| Production acceptée par l'opérateur | 80 000 € |
| Facturé | 70 000 € |
| Coûts réellement engagés | 60 000 € |

| Résultat attendu (calculé par le système) | Montant |
|---|---|
| Marge prévisionnelle initiale (commande − budget) | 25 000 € |
| Marge sur production acceptée (production acceptée − coûts engagés) | 20 000 € |
| Marge prévisionnelle sur coût réel | 20 000 € |
| Production acceptée non facturée (production acceptée − facturé) | 10 000 € |

Marges opérationnelles, avant frais indirects non affectés. Ce scénario deviendra un test automatisé de
`telecom_cost_control` alimenté uniquement par commandes, déclarations, pointages et achats.
