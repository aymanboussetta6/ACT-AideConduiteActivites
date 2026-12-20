# Connecteur Logiciel comptable

Rôle : export des factures, avoirs, règlements ; import des encaissements.

**Statut : en attente de fichiers d'exemple réels.** Aucun format n'est supposé (règle absolue n° 10).

## À fournir avant développement

* 5 à 10 fichiers d'échange **réels et anonymisés**, au format exact produit ou attendu par l'outil
  (CSV, XLSX, XML ou JSON), couvrant les cas normaux **et** les anomalies (lignes en double, champs vides,
  valeurs inattendues, rejets).
* Pour chaque fichier : sens (import dans Odoo ou export depuis Odoo), fréquence, qui le produit, où il est déposé.
* La signification des colonnes et des codes (statuts, types de prestations…), et l'identifiant unique de chaque ligne.

Les fichiers d'exemple sont à déposer dans `integrations/accounting/samples/` **uniquement s'ils sont anonymisés** ;
sinon les transmettre hors du dépôt.

Le moteur d'échange est livré (module `telecom_exchange`, phase 7) : mapping, prévisualisation, détection des
doublons, rapport d'erreurs, intégration transactionnelle, archivage et historique du fichier. Le connecteur
**Logiciel comptable** existe dans Odoo (Échanges › Configuration › Connecteurs) à l'état **« en attente de fichiers réels »** :
il ne peut rien importer. À réception des fichiers : déposer les exemples sur le connecteur, écrire le mapping
et les colonnes clés, ajouter les tests sur ces fichiers, puis valider le connecteur.

En attendant le format réel du logiciel comptable, l'export comptable de `telecom_billing` produit un fichier
**FEC** (format légal français) avec rapprochement par lot (décision D20 à confirmer). Le compte rendu d'import
du logiciel comptable se saisit à la main sur le lot (nombre de pièces, total) jusqu'à ce que son format soit
connu.
