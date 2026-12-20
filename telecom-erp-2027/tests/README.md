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
* **Recette (phase 8)** : `tests/addons/test_telecom_acceptance/` – chaîne de bout en bout couvrant les critères
  d'acceptation 1 à 13 du cahier des charges (`test_acceptance.py`), audit des droits (`test_security_audit.py`),
  procédure de reprise des données sur les modèles fictifs (`test_reprise.py`). Correspondance critère → test :
  `docs/recette/RECETTE.md`.
* **Performance** : `scripts/perf/generate_volume.py` (données fictives, refusé si `ENVIRONMENT=prod`) puis
  `scripts/perf/measure.py`, sur une instance jetable (voir l'en-tête des scripts).

Lancer tous les tests (conteneurs et base jetables, n'affecte aucune instance) :

```bash
scripts/run_tests.sh                 # tous les modules
scripts/run_tests.sh telecom_core    # un module et son module de test
scripts/run_tests.sh test_telecom_acceptance   # recette de bout en bout, sécurité, reprise
```

Données : uniquement fictives ou anonymisées. Jamais de données clients réelles.
