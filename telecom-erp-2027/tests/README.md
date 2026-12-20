# Tests

* **Tests unitaires et fonctionnels** : dans chaque module (`addons/telecom/<module>/tests/`).
* **Modules de test** : `tests/addons/test_<module>/`, modèles factices pour tester les mixins ; jamais installés
  en production.
* `functional/`, `integration/`, `security/` : scénarios transverses. Le scénario financier complet NGT-2027-0001
  (commande → production → pointage → achats → facture → marges) est testé de bout en bout dans
  `telecom_cost_control` (`test_financial_scenario_ngt_2027_0001`) ; ses étapes restent testées dans
  `telecom_project`, `telecom_production`, `telecom_timesheet` et `telecom_purchase`. Les droits par profil sont
  testés dans chaque module et dans `telecom_dashboard`. Le moteur d'échange est testé avec un connecteur
  fictif : les tests des connecteurs FMAPP, COS, ACT et comptabilité s'écriront sur les fichiers réels anonymisés.

Lancer tous les tests (conteneurs et base jetables, n'affecte aucune instance) :

```bash
scripts/run_tests.sh                 # tous les modules
scripts/run_tests.sh telecom_core    # un module et son module de test
```

Données : uniquement fictives ou anonymisées. Jamais de données clients réelles.
