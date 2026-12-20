# Manuel responsable d'affaires

Vous pilotez vos affaires de la commande à la facturation : commande, budget, interventions, contrôle de la
production, validation des heures, achats et suivi de la marge.

## 1. Créer et lancer une affaire

**ERP Télécom › Affaires › Affaires › Nouveau**

* Client, agence, **centre de coûts** (proposé s'il n'y en a qu'un pour l'agence), type d'activité, BPU (proposé :
  le BPU actif du client), responsable. Le numéro (ex. `NGT-2027-0001`) est attribué à l'enregistrement.
* **Commande client** (bouton ou ERP Télécom › Affaires › Commandes clients) : la référence de commande du client
  est unique, une même commande ne peut pas être saisie deux fois ; les prix viennent du BPU.
* **Budget** : budget initial par nature de coût ; il est figé au lancement (les révisions restent tracées).
* **Lancer l'affaire**, puis créer les **sites** et les **interventions** (responsable, équipe, dates).

## 2. Contrôler la production

**Tableaux de bord › Responsable d'affaires › Ma production** ou ERP Télécom › Production › Déclarations

| Étape | Bouton | Effet |
|---|---|---|
| Déclarée par le technicien | **Contrôler** | passe « En contrôle » ; rattachez la ligne de commande si besoin |
| En contrôle | **Valider** ou **Renvoyer en correction** (motif) | validée en interne (justificatifs requis vérifiés et figés) ou retour au technicien |
| Validée | **Transmettre au client** | en attente de l'acceptation |
| Transmise | **Acceptation du client** / **Rejet du client** | quantités acceptées enregistrées, ou rejet motivé (compté sur l'affaire) |
| Rejetée | **Reprendre en correction** | retour au technicien, nouvelle déclaration |
| Acceptée | **Rendre facturable** | disponible pour la facturation |

Toutes les étapes sont historisées (qui, quand, ancien et nouvel état) ; rien n'est effacé.

## 3. Valider les heures

**Tableaux de bord › Responsable d'affaires › Pointages à valider** : sélectionnez les lignes, **Valider** ou
**Refuser** (motif). Le coût horaire chargé de la période est appliqué automatiquement. Une erreur sur une ligne
validée se corrige par **Corriger (contre-ligne)** : la ligne d'origine reste, une ligne inverse l'annule.

## 4. Achats et sous-traitance

**ERP Télécom › Achats › Achats et sous-traitance** : chaque commande fournisseur est rattachée à une affaire (ou
à un centre de coûts) avec sa **nature de coût** ; à la confirmation, son montant s'ajoute aux coûts engagés.

## 5. Suivre la marge

Onglet **Contrôle de gestion** de l'affaire, ou **Tableaux de bord › Responsable d'affaires › Mes affaires et
marges** : CA commandé, produit, accepté, facturé ; coûts engagés et réels ; marges et écart au budget. Lisez la
zone **Limites** : elle signale toute donnée manquante (pas de commande, pas de budget, aucun coût enregistré…)
qui rend la marge incomplète.
