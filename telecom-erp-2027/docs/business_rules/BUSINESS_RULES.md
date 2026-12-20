# Règles de gestion – ERP Télécom 2027

Chaque règle a un identifiant, le module qui la porte et le test qui la prouve. Une règle n'est « en place »
que si son test passe.

| ID | Règle | Module | Mécanisme | Statut |
|---|---|---|---|---|
| RG-01 | Une commande client est rattachée à un client et à une affaire | `telecom_project` | confirmation de `sale.order` refusée sans affaire, avec un projet standard, une affaire d'un autre client ou une affaire clôturée / annulée ; une commande confirmée garde son affaire | ✅ testé |
| RG-02 | Chaque affaire appartient à une agence et à un centre de coûts (le centre appartient à l'agence) | `telecom_agency` + `telecom_project` | `telecom.agency.mixin` + contrainte sur l'affaire | ✅ testé |
| RG-03 | Chaque site est rattaché à une affaire | `telecom_project` | champ requis, projet standard refusé, code unique par affaire | ✅ testé |
| RG-04 | Chaque intervention a une équipe ou un technicien responsable | `telecom_project` | contrainte sur la tâche d'affaire (intervention) ; le site appartient à l'affaire de la tâche | ✅ testé |
| RG-05 | Chaque déclaration de production est traçable (qui, quand, quoi, chaque changement d'état) | `telecom_core` + `telecom_production` | numéro PROD-AAAA-NNNNN, déclarant et validateur datés, chaque changement d'état, chaque modification de ligne et chaque rejet journalisés | ✅ testé |
| RG-06 | Les heures sont rattachées à une affaire et, si nécessaire, à un site et une intervention | `telecom_timesheet` | champs + contraintes selon l'activité | 🟡 |
| RG-07 | Les coûts sont affectés automatiquement au bon centre de coûts | `telecom_cost_control` | analytique dérivée de l'affaire | 🟡 |
| RG-08 | Une production rejetée ne peut pas être facturée | `telecom_production` + `telecom_billing` | seule une production acceptée par le client devient « éligible à facturation » ; une production rejetée doit être corrigée puis de nouveau acceptée ✅ ; facture limitée aux productions éligibles 🟡 (phase 6) | ✅ testé (production) |
| RG-09 | Une production déjà facturée ne peut pas être facturée une seconde fois | `telecom_core` + `telecom_billing` | état « facturé » verrouillé sans transition sortante ✅ (socle et déclarations de production) ; lien unique ligne de production ↔ ligne de facture : contrainte en place, testée avec la facturation 🟡 | ✅ socle testé |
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
| RG-20 | Une marge calculée sur des données incomplètes affiche ses limites | `telecom_cost_control` | indicateur de complétude (pointages non validés, achats non reçus…) | 🟡 (indicateur « limites du calcul » sur l'affaire ✅ phase 3) |
| RG-21 | Le journal d'audit ne peut être ni modifié ni supprimé | `telecom_core` | `write`/`unlink` refusés | ✅ testé |
| RG-22 | Chaque utilisateur ne voit que les données de ses agences (une direction autorisée couvre ses agences) ; la direction générale voit tout | `telecom_core` + `telecom_agency` + modules métiers | groupes + lignes `ir.access` `child_of user.telecom_agency_ids` (modèles spécifiques) et restrictions sur `user.telecom_visible_agency_ids` (projets, tâches, commandes) | ✅ testé (affaires, interventions, commandes, sites, productions, documents, employés) |
| RG-23 | Un utilisateur ne peut ni créer un document dans une agence non autorisée, ni y déplacer un document | `telecom_agency` | contrôle des droits après écriture dans `telecom.agency.mixin` | ✅ testé |
| RG-24 | Un retrait ou un ajout d'autorisation, ou un changement de rattachement d'agence, s'applique immédiatement | `telecom_agency` | invalidation du cache des droits | ✅ testé |
| RG-25 | Chaque centre de coûts a un compte analytique dédié, tenu à jour automatiquement | `telecom_agency` | création et synchronisation automatiques | ✅ testé |
| RG-26 | Un intérimaire ou un sous-traitant est rattaché à son entreprise d'origine | `telecom_agency` | contrainte sur l'employé | ✅ testé |
| RG-27 | Un numéro de commande client n'est enregistré qu'une fois par client (hors commandes annulées) | `telecom_project` | contrainte sur `sale.order` | ✅ testé |
| RG-28 | Un BPU actif est figé : un changement de prix passe par une nouvelle version, dont l'activation clôt la précédente | `telecom_crm` | workflow du BPU, lignes modifiables seulement en brouillon | ✅ testé |
| RG-29 | Deux BPU actifs d'un même client, opérateur et contrat ne se chevauchent pas | `telecom_crm` | contrainte sur les dates | ✅ testé |
| RG-30 | Le prix d'une prestation sur un devis vient du BPU de l'affaire, sinon du BPU actif du client à la date | `telecom_crm` + `telecom_project` | calcul du prix de la ligne de vente | ✅ testé |
| RG-31 | Au lancement de l'affaire, le budget initial est figé ; les révisions sont historisées ; une affaire clôturée ou annulée n'est plus modifiable | `telecom_project` | contrôles sur les lignes de budget et workflow de l'affaire | ✅ testé |
| RG-32 | Une affaire numérotée ne redevient pas un projet standard et ne se supprime qu'« à lancer » | `telecom_project` | workflow + contrôle d'écriture | ✅ testé |
| RG-33 | Budgets, marges et prix des BPU sont réservés aux responsables d'affaires, à la direction et au contrôle de gestion | `telecom_crm` + `telecom_project` + `telecom_production` | groupes sur les champs et droits `ir.access` (prix et montants de production compris) | ✅ testé |
| RG-34 | Le prix d'une ligne de production vient du BPU de l'affaire et reste figé (une nouvelle version du BPU ne revalorise pas les déclarations existantes) ; une prestation hors BPU ne se déclare qu'avec un prix saisi par un responsable | `telecom_production` | prix calculé à la saisie, stocké ; contrôle à la déclaration | ✅ testé |
| RG-35 | Quantité validée ≤ quantité déclarée ; au contrôle, seules les quantités validées se modifient ; une reprise en correction remet les quantités validées à zéro (anciennes valeurs dans le journal) | `telecom_production` | contraintes et droits de modification par état | ✅ testé |
| RG-36 | Un technicien déclare et voit ses quantités, sans les montants ; seuls les responsables d'affaires contrôlent, valident, transmettent, rejettent et acceptent | `telecom_production` | contrôle de groupe sur chaque action, champs financiers réservés | ✅ testé |
| RG-37 | Un rejet est motivé (motif + commentaire), conservé et non modifiable ; rejet interne → « à corriger », rejet client → « rejetée » puis reprise en correction | `telecom_production` | modèle `telecom.production.rejection` inaltérable | ✅ testé |
| RG-38 | L'acceptation client exige une référence ou une pièce justificative (cas d'une acceptation hors échange de fichiers) ; une production acceptée n'est rendue facturable qu'avec sa commande client confirmée | `telecom_production` | assistant d'acceptation, contrôles d'état | ✅ testé |
| RG-39 | Une production ne se déclare que sur une affaire en cours ou aux travaux terminés, jamais sur une affaire clôturée ou annulée ; site, intervention et commande appartiennent à l'affaire | `telecom_production` | contrôles à la création et à la déclaration, contraintes | ✅ testé |
| RG-40 | Un document déposé n'est jamais modifié : il est remplacé par une nouvelle version ; les versions remplacées sont conservées et ne se suppriment pas ; seule la version en vigueur peut être supprimée, par son auteur ou un responsable (la précédente redevient en vigueur), et la suppression est journalisée | `telecom_document` | contrôles d'écriture et de suppression, journal d'audit | ✅ testé |
| RG-41 | Une déclaration ne peut être validée sans les justificatifs des types marqués « requis » (éventuellement limités à certains types d'activité) ; les justificatifs sont figés dès la validation interne et rouverts par une reprise en correction | `telecom_document` | extension du contrôle de validation de la production | ✅ testé |

Acceptation **hors échange de fichiers** (courriel, PV, capture) : en place depuis la phase 4 (RG-38), avec le
même historique que les autres changements d'état (RG-05).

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

Marges opérationnelles, avant frais indirects non affectés. La marge prévisionnelle initiale (25 000 €) est
testée depuis la phase 3 (`telecom_project`, `test_financial_scenario` : commande confirmée de 100 × 1 000 € au
prix du BPU, budget 45 000 + 30 000 €). La production acceptée (80 000 €) et son report sur l'affaire sont testés
depuis la phase 4 (`telecom_production`, `test_financial_scenario_accepted_production` : déclarations de 50 et
30 prestations à 1 000 € acceptées, une déclaration en cours non comptée). Le reste du scénario deviendra un test automatisé de
`telecom_cost_control` alimenté uniquement par commandes, déclarations, pointages et achats.
