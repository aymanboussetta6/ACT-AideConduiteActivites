# Tests

* **Tests unitaires et fonctionnels** : dans chaque module (`addons/telecom/<module>/tests/`).
* **Modules de test** : `tests/addons/test_<module>/`, modèles factices pour tester les mixins ; jamais installés
  en production.
* `functional/`, `integration/`, `security/` : scénarios transverses (chaîne commande → production → facture,
  scénario financier NGT-2027-0001, droits par profil), ajoutés à partir de la phase 3.

Lancer tous les tests (conteneurs et base jetables, n'affecte aucune instance) :

```bash
scripts/run_tests.sh                 # tous les modules
scripts/run_tests.sh telecom_core    # un module et son module de test
```

Données : uniquement fictives ou anonymisées. Jamais de données clients réelles.
