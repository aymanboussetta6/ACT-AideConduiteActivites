# Manuel administrateur fonctionnel

## Organisation et utilisateurs

* **ERP Télécom › Configuration › Organisation** : directions, agences (code unique), centres de coûts (un compte
  analytique est créé automatiquement).
* **Paramètres › Utilisateurs** : un compte nominatif par personne. Onglet **ERP Télécom** : profil (technicien,
  responsable d'affaires, directeur des opérations, contrôle de gestion, direction générale, administrateur),
  agences autorisées et agence par défaut. Une modification d'autorisation s'applique immédiatement.
* Départ d'un collaborateur : **archiver** le compte le jour même (jamais supprimer : l'historique est conservé).
* Fiche employé : agence, centre de coûts, catégorie (salarié, intérimaire, sous-traitant avec son entreprise).

## Référentiels

* **Référentiel commercial** : opérateurs, prestations, BPU. Un BPU se prépare en brouillon, s'active (il est
  alors figé) ; une nouvelle version remplace la précédente à sa date d'effet.
* **Configuration** : types d'activités, types de documents (cocher « requis » pour les justificatifs exigés
  à la validation, décision D13), motifs de rejet, connecteurs.

## Connecteurs et reprise de données

* Les connecteurs FMAPP, COS, ACT et comptabilité restent « en attente de fichiers réels » jusqu'à réception de
  fichiers d'exemple : bouton **Fichiers réels reçus**, correspondance des colonnes, **Valider la correspondance**.
* Reprise initiale : `docs/recette/REPRISE_DONNEES.md` (connecteurs `REPRISE-*`).

## Traçabilité et sécurité

* **ERP Télécom › Traçabilité › Journal d'audit** et **Échanges › Historique des échanges** : non modifiables.
* Double authentification : Préférences › Sécurité du compte (obligatoire pour l'administrateur).
* Règles et paramètres de sécurité : `docs/deployment/SECURITE.md`. Exploitation, supervision, sauvegardes :
  `docs/deployment/DEPLOYMENT.md` et `SUPERVISION.md`.
