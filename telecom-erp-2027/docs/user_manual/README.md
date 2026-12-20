# Manuels utilisateurs – ERP Télécom 2027

Un manuel par profil, utilisé comme support de formation (voir `docs/deployment/MISE_EN_PRODUCTION.md` § 5).

| Profil | Manuel |
|---|---|
| Technicien, chef d'équipe | [TECHNICIEN.md](TECHNICIEN.md) |
| Responsable d'affaires | [RESPONSABLE_AFFAIRES.md](RESPONSABLE_AFFAIRES.md) |
| Contrôle de gestion, comptabilité, DAF | [CONTROLE_GESTION.md](CONTROLE_GESTION.md) |
| Directeur des opérations, direction générale | [DIRECTION.md](DIRECTION.md) |
| Administrateur fonctionnel | [ADMINISTRATEUR.md](ADMINISTRATEUR.md) |

Accès : `https://<nom du serveur>` depuis le réseau de l'entreprise ou le VPN, sur ordinateur ou smartphone.
Chaque utilisateur ne voit que les agences qui lui sont autorisées et les menus de son profil.

Cycle de vie d'une affaire, en résumé :

```
Commande client ─► Affaire lancée ─► Interventions ─► Production déclarée ─► contrôlée ─► validée
                                         │                                                  │
                                    Heures pointées ─► validées          transmise au client ─► acceptée ─► facturable
                                    Achats / sous-traitance                                              │
                                                                         Facture ─► export comptable ◄───┘
                          Contrôle de gestion : coûts, marges, alertes, photographies quotidiennes
```
