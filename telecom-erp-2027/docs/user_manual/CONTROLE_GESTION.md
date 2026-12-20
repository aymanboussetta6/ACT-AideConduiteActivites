# Manuel contrôle de gestion, comptabilité et DAF

## 1. Facturer la production

**ERP Télécom › Facturation › Production à facturer** (ou bouton **Facturer la production** sur l'affaire)

* Seule la production **facturable** (acceptée par le client) peut être facturée : une facture par commande
  client, une ligne par prestation au prix figé du BPU, analytique de l'affaire.
* Une production ne peut être facturée **qu'une seule fois**. Une facture de production comptabilisée ne se remet
  pas en brouillon : la corriger par un **avoir** (la production reste « facturée », décision D18).

## 2. Exporter vers la comptabilité

**ERP Télécom › Facturation › Exports comptables › Nouveau**

1. Date limite des pièces (« Pièces jusqu’au »), puis **Charger les pièces à exporter** : contrôle débit = crédit
   et rapprochement.
2. **Générer le fichier** (format FEC en attendant le format du logiciel comptable, décision D20).
3. Après import dans le logiciel comptable : **Intégré en comptabilité**, ou **Rejet comptable** avec le motif ;
   une pièce déjà exportée ne peut pas l'être une seconde fois (sauf après rejet).

## 3. Coûts horaires chargés

**ERP Télécom › Pointage › Coûts horaires chargés** (réservé au contrôle de gestion et à la direction) : un coût
par collaborateur et par période, sans chevauchement. Le coût de la période est figé sur chaque heure validée ;
une heure sans coût est signalée.

## 4. Contrôle de gestion

| Menu | Usage |
|---|---|
| Contrôle de gestion › Coûts par affaire | coûts consolidés (heures, achats, factures fournisseurs) par affaire, nature, agence |
| Contrôle de gestion › Coûts non affectés | coûts sans affaire : à imputer |
| Contrôle de gestion › Alertes | dépassement de budget, marge négative, production non facturée, retard de facturation (30 jours), pointages excessifs (48 h / semaine), impayés |
| Contrôle de gestion › Marges par affaire | photographies quotidiennes des marges (historique non modifiable) |
| Tableaux de bord › DAF | factures, retards de paiement, engagements, écarts budgétaires |

Les définitions des indicateurs (marge initiale, sur production acceptée, réelle…) sont dans
`docs/business_rules/BUSINESS_RULES.md`. Une marge affichée avec des **limites** est incomplète : ne la
communiquez pas sans ces limites (règle absolue n° 7).

## 5. Imports

**ERP Télécom › Échanges › Imports** : tout fichier passe par la prévisualisation et le contrôle (erreurs,
doublons) avant **Valider et intégrer** ; l'intégration est tout ou rien et le fichier est archivé.
