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
| RG-06 | Les heures sont rattachées à une affaire et, si nécessaire, à un site et une intervention | `telecom_timesheet` | ligne de temps sur l'affaire ; site de l'affaire et de l'intervention ; activité exigée à la soumission, intervention exigée si l'activité le demande | ✅ testé |
| RG-07 | Les coûts sont affectés automatiquement au bon centre de coûts | `telecom_project` + `telecom_timesheet` + `telecom_purchase` + `telecom_billing` + `telecom_cost_control` | compte du centre de coûts porté par l'affaire et recopié par Odoo sur les lignes de temps, d'achat et de facture ; achat de frais généraux sur le centre choisi ; consolidation par centre de coûts dans `telecom.cost.entry`, coûts sans affaire ni centre signalés « non affectés » | ✅ testé |
| RG-08 | Une production rejetée ne peut pas être facturée | `telecom_production` + `telecom_billing` | seule une production acceptée par le client devient « éligible à facturation » ; une production rejetée doit être corrigée puis de nouveau acceptée ; l'assistant de facturation n'accepte que des productions facturables | ✅ testé |
| RG-09 | Une production déjà facturée ne peut pas être facturée une seconde fois | `telecom_core` + `telecom_billing` | état « facturé » verrouillé sans transition sortante ; lien unique ligne de production ↔ ligne de facture ; une production déjà sur une facture (même brouillon) n'est plus proposée ; la facture comptabilisée ne repasse pas en brouillon | ✅ testé |
| RG-10 | Toute modification financière ou opérationnelle importante est historisée | `telecom_core` | `telecom.audit.mixin`, journal inaltérable | ✅ testé |
| RG-11 | L'état d'un document ne change que par les actions du workflow, selon des transitions déclarées | `telecom_core` | `telecom.workflow.mixin` | ✅ testé |
| RG-12 | Un document verrouillé (facturé, annulé…) n'est plus modifiable ni supprimable | `telecom_core` | `_telecom_locked_states` | ✅ testé |
| RG-13 | Numérotation automatique, unique, annuelle (ex. NGT-2027-0001) | `telecom_core` | `telecom.reference.mixin` + `ir.sequence` à plages annuelles | ✅ testé |
| RG-14 | Une ligne de temps ne peut pas être validée deux fois | `telecom_timesheet` | circuit brouillon → soumise → validée / refusée ; soumise et validée = verrouillées (heures, affaire, coût, suppression) | ✅ testé |
| RG-15 | Une correction d'heures laisse une trace | `telecom_timesheet` | contre-ligne validée (heures et coût négatifs) + nouvelle ligne en brouillon, une seule correction par ligne ; journal d'audit | ✅ testé |
| RG-16 | Les heures supplémentaires sont identifiées | `telecom_timesheet` | rapport hebdomadaire par employé : heures au-delà de la référence de la société (35 h par défaut, modifiable) ; règles RH détaillées (jour, majorations, contingent) à fournir (D15) | ✅ testé (semaine) |
| RG-17 | Le coût horaire est historisé : un ancien pointage n'est jamais revalorisé au tarif actuel | `telecom_timesheet` | `telecom.employee.cost` par période (sans chevauchement) + coût figé sur la ligne | ✅ testé |
| RG-18 | Aucune donnée externe intégrée sans contrôle (prévisualisation, doublons, rapport d'erreurs, validation) | `telecom_exchange` | lot d'import en 12 étapes (voir RG-56) : rien n'est intégré sans prévisualisation sans erreur et action explicite de l'utilisateur | ✅ testé (moteur, connecteur fictif) ; connecteurs FMAPP / COS / ACT / comptabilité en attente de fichiers réels |
| RG-19 | Aucune double écriture comptable : Odoo exporte, le logiciel comptable reste la référence | `telecom_billing` | statut d'export par pièce, index unique « une pièce dans un seul lot actif », rapprochement obligatoire avant de déclarer un lot intégré (voir RG-49) | ✅ testé (format FEC en attendant le format du logiciel comptable, D20) |
| RG-20 | Une marge calculée sur des données incomplètes affiche ses limites | `telecom_project` + modules métiers + `telecom_cost_control` | « limites du calcul » sur l'affaire, reprises par le moteur de marge et les photographies : aucune commande, budget non saisi, sources non installées, heures non validées, lignes sans coût horaire, demandes de prix non confirmées, factures brouillon non comptées, production ou facturation sans aucun coût enregistré | ✅ testé |
| RG-21 | Le journal d'audit ne peut être ni modifié ni supprimé | `telecom_core` | `write`/`unlink` refusés | ✅ testé |
| RG-22 | Chaque utilisateur ne voit que les données de ses agences (une direction autorisée couvre ses agences) ; la direction générale voit tout | `telecom_core` + `telecom_agency` + modules métiers | groupes + lignes `ir.access` `child_of user.telecom_agency_ids` (modèles spécifiques) et restrictions sur `user.telecom_visible_agency_ids` (projets, tâches, commandes, lignes de temps, achats) | ✅ testé (affaires, interventions, commandes, sites, productions, documents, employés, heures, achats) |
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
| RG-33 | Budgets, marges et prix des BPU sont réservés aux responsables d'affaires, à la direction et au contrôle de gestion | `telecom_crm` + `telecom_project` + `telecom_production` + `telecom_timesheet` + `telecom_purchase` | groupes sur les champs et droits `ir.access` (prix et montants de production, coûts de main-d'œuvre, engagé d'achats compris) | ✅ testé |
| RG-34 | Le prix d'une ligne de production vient du BPU de l'affaire et reste figé (une nouvelle version du BPU ne revalorise pas les déclarations existantes) ; une prestation hors BPU ne se déclare qu'avec un prix saisi par un responsable | `telecom_production` | prix calculé à la saisie, stocké ; contrôle à la déclaration | ✅ testé |
| RG-35 | Quantité validée ≤ quantité déclarée ; au contrôle, seules les quantités validées se modifient ; une reprise en correction remet les quantités validées à zéro (anciennes valeurs dans le journal) | `telecom_production` | contraintes et droits de modification par état | ✅ testé |
| RG-36 | Un technicien déclare et voit ses quantités, sans les montants ; seuls les responsables d'affaires contrôlent, valident, transmettent, rejettent et acceptent | `telecom_production` | contrôle de groupe sur chaque action, champs financiers réservés | ✅ testé |
| RG-37 | Un rejet est motivé (motif + commentaire), conservé et non modifiable ; rejet interne → « à corriger », rejet client → « rejetée » puis reprise en correction | `telecom_production` | modèle `telecom.production.rejection` inaltérable | ✅ testé |
| RG-38 | L'acceptation client exige une référence ou une pièce justificative (cas d'une acceptation hors échange de fichiers) ; une production acceptée n'est rendue facturable qu'avec sa commande client confirmée | `telecom_production` | assistant d'acceptation, contrôles d'état | ✅ testé |
| RG-39 | Une production ne se déclare que sur une affaire en cours ou aux travaux terminés, jamais sur une affaire clôturée ou annulée ; site, intervention et commande appartiennent à l'affaire | `telecom_production` | contrôles à la création et à la déclaration, contraintes | ✅ testé |
| RG-40 | Un document déposé n'est jamais modifié : il est remplacé par une nouvelle version ; les versions remplacées sont conservées et ne se suppriment pas ; seule la version en vigueur peut être supprimée, par son auteur ou un responsable (la précédente redevient en vigueur), et la suppression est journalisée | `telecom_document` | contrôles d'écriture et de suppression, journal d'audit | ✅ testé |
| RG-41 | Une déclaration ne peut être validée sans les justificatifs des types marqués « requis » (éventuellement limités à certains types d'activité) ; les justificatifs sont figés dès la validation interne et rouverts par une reprise en correction | `telecom_document` | extension du contrôle de validation de la production | ✅ testé |
| RG-42 | Une ligne de temps d'affaire se soumet avec une durée positive et une activité ; durée = fin − début − pause, une fin avant le début est un travail de nuit (passage de minuit) ; elle se crée en brouillon, se supprime seulement en brouillon ou refusée | `telecom_timesheet` | calcul et contrôles à la saisie et à la soumission | ✅ testé |
| RG-43 | Seul un responsable d'affaires valide ou refuse des heures ; un refus est motivé ; on ne valide pas ses propres heures (sauf direction générale) ; un collaborateur ne soumet que ses heures | `telecom_timesheet` | contrôles sur les actions | ✅ testé |
| RG-44 | Les coûts horaires chargés ne sont visibles et modifiables que par le contrôle de gestion et la direction générale ; une ligne sans coût horaire connu est signalée et comptée dans les limites de la marge | `telecom_timesheet` | groupes sur les champs, droits `ir.access` | ✅ testé |
| RG-45 | Une commande fournisseur se confirme seulement si elle porte une affaire en cours (ni clôturée ni annulée) ou, pour des frais généraux, un centre de coûts ; affaire et centre de coûts sont figés une fois la commande confirmée | `telecom_purchase` | contrôle à la confirmation et à l'écriture | ✅ testé |
| RG-46 | Chaque achat a une nature de coût (sous-traitance si le fournisseur est sous-traitant, achats sinon, modifiable par ligne) ; l'engagé d'une affaire compte les commandes confirmées, hors taxes ; les demandes de prix non confirmées sont signalées dans les limites de la marge | `telecom_purchase` | calculs sur la commande et l'affaire | ✅ testé |
| RG-47 | Une facture client de travaux ne se crée qu'à partir de productions facturables : une facture par commande client, une ligne par prestation au prix figé de la production, axes analytiques de l'affaire ; une ligne d'article d'affaire sans production (hors acompte) bloque la validation | `telecom_billing` | assistant « Facturer la production », contrôle à la comptabilisation | ✅ testé |
| RG-48 | Une facture de production comptabilisée ne repasse ni en brouillon ni en annulé : on corrige par un avoir ; un avoir ne rend pas la production refacturable (D18) ; article, quantité, prix, remise et unité d'une ligne liée à une production sont figés | `telecom_billing` | contrôles sur la facture et ses lignes ; annuler ou supprimer une facture brouillon libère ses productions | ✅ testé |
| RG-49 | Une pièce comptable n'est exportée qu'une fois : une seule ligne « dans le lot » ou « exportée » par pièce ; une pièce dans un lot ou exportée ne repasse pas en brouillon ; un rejet comptable est motivé et rend la pièce de nouveau exportable ; un lot n'est déclaré intégré qu'une fois rapproché (nombre de pièces et total identiques au compte rendu du logiciel comptable) | `telecom_billing` | index unique, workflow du lot, rapprochement | ✅ testé |
| RG-50 | Les coûts d'une affaire sont consolidés depuis les données sources, sans ressaisie : heures validées (engagé et réel), commandes fournisseurs confirmées hors taxes (engagé), factures fournisseurs comptabilisées (réel), par nature de coût | `telecom_cost_control` | vue `telecom.cost.entry` | ✅ testé |
| RG-51 | Les règles de calcul des indicateurs sont centralisées dans un seul moteur, utilisé par l'affaire, les photographies et les tableaux de bord (définitions ci-dessous) | `telecom_cost_control` | `telecom.margin.engine` | ✅ testé (scénario NGT-2027-0001) |
| RG-52 | Les alertes sont calculées par le moteur : dépassement de budget, marge négative, production non facturée, retard de facturation (production acceptée non facturée depuis plus de 30 jours, modifiable par société), pointages excessifs (plus de 48 h par semaine, modifiable), factures échues impayées ; coûts non affectés listés à part | `telecom_cost_control` | moteur + paramètres de la société | ✅ testé |
| RG-53 | L'historique des marges est conservé : une photographie quotidienne (et à la demande) par affaire, jamais modifiée ni supprimée | `telecom_cost_control` | `telecom.margin.snapshot`, tâche planifiée | ✅ testé |
| RG-54 | Les tableaux de bord DG, DAF, directeur des opérations et responsable d'affaires sont réservés à leur profil et ne montrent que les agences de l'utilisateur (analyse des factures comprise) | `telecom_dashboard` + `telecom_billing` | menus par groupe, restrictions `ir.access` | ✅ testé |
| RG-55 | Un connecteur n'importe rien tant qu'il est « en attente de fichiers réels » ; il n'est validé qu'avec des fichiers exemples, un modèle cible autorisé, un mapping et des colonnes clés ; seul l'administrateur fonctionnel le configure | `telecom_exchange` | workflow du connecteur, droits | ✅ testé |
| RG-56 | Un lot d'import suit les 12 étapes du cahier des charges : système source, fichier, détection du format, mapping, prévisualisation, contrôle des données (y compris les règles du modèle cible, par simulation annulée), doublons (dans le fichier et avec les imports précédents), rapport d'erreurs, validation par l'utilisateur, intégration en une seule transaction (tout ou rien), fichier archivé, historique ; un même fichier n'est pas intégré deux fois | `telecom_exchange` | `telecom.import.batch` | ✅ testé |
| RG-57 | Le journal des échanges ne peut être ni modifié ni supprimé ; un fichier XML ne peut ni charger d'entité externe ni accéder au réseau | `telecom_exchange` | `telecom.sync.log`, analyseur XML durci | ✅ testé |
| RG-58 | La reprise des données de référence (tiers, prestations, prix des BPU en brouillon, collaborateurs, coûts horaires, sites) passe par des connecteurs de reprise et les 12 étapes du moteur ; un lien n'est recherché que parmi les enregistrements autorisés (ex. BPU en brouillon) ; aucune pièce financière n'est importable | `telecom_exchange` | connecteurs `REPRISE-*`, filtre de recherche contrôlé, liste des modèles cibles autorisés | ✅ testé (`test_reprise`, `test_lookup_domain`) |
| RG-59 | Aucun modèle spécifique n'est ouvert au portail ou au public ; le technicien ne lit aucun montant ; coûts horaires, exports, connecteurs et journaux sont réservés ; tous les modèles ont des droits par groupe | tous | `ir.access`, groupes | ✅ testé (`test_security_audit`) |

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

Marges opérationnelles, avant frais indirects non affectés. Le scénario complet est un test automatisé depuis la
phase 6 (`telecom_cost_control`, `test_financial_scenario_ngt_2027_0001`), alimenté uniquement par une commande
(100 × 1 000 €), un budget (45 000 + 30 000 €), des déclarations acceptées (50 + 20 facturées, 10 acceptées non
facturées), 400 heures validées à 50 €/h (20 000 €) et des commandes fournisseurs confirmées (30 000 € de
sous-traitance + 10 000 € de matériel ; une demande de prix non confirmée n'est pas comptée et apparaît dans les
limites). Les étapes précédentes restent testées dans leurs modules (`telecom_project`, `telecom_production`,
`telecom_purchase`).

« Marge prévisionnelle sur coût réel » est calculée, en attendant validation (D19), comme production acceptée −
coûts engagés (= 20 000 €). Une marge à terminaison (reste à produire × taux prévu) demande une règle à valider.

## Définitions du moteur de marge (`telecom.margin.engine`)

| Indicateur | Calcul |
|---|---|
| CA commandé | commandes client confirmées de l'affaire, hors taxes |
| CA produit | déclarations validées, transmises, acceptées, facturables ou facturées (montant validé HT) |
| CA accepté | déclarations acceptées par le client (y compris facturables et facturées) |
| CA facturé | factures et avoirs clients comptabilisés de l'affaire, hors taxes |
| CA encaissé | montant TTC réglé des factures clients |
| Coûts engagés | heures validées + commandes fournisseurs confirmées (HT) |
| Coûts réels | heures validées + factures fournisseurs comptabilisées (HT) |
| Marge initiale | CA commandé − budget initial |
| Marge budgétée actualisée | CA commandé − budget révisé |
| Marge sur production acceptée | CA accepté − coûts engagés (taux = marge / CA accepté) |
| Marge réelle | CA facturé − coûts réels |
| Écart au budget | budget révisé − coûts engagés (négatif = dépassement) |
| Production acceptée non facturée | CA accepté − production facturée |
| Reste à facturer | CA commandé − CA facturé |

Trésorerie : non calculée tant que les relevés bancaires ne sont pas importés (encaissements seulement).
