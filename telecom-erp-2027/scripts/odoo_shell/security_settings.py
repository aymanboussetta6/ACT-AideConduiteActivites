# Exécuté par « odoo shell » à chaque déploiement : paramètres de sécurité lus dans .env (voir .env.example).
# Idempotent. Les valeurs vides gardent le comportement d'Odoo.
import os

ICP = env['ir.config_parameter'].sudo()  # noqa: F821 (env fourni par odoo shell)


def setting(variable, parameter, convert=int):
    """Paramètre entier d'Odoo 20 (set_int) ; une variable vide rend la valeur par défaut d'Odoo."""
    value = os.environ.get(variable, '').strip()
    ICP.set_int(parameter, convert(value) if value else None)
    print(f"{parameter} = {ICP.get_int(parameter) or 'valeur par défaut d’Odoo'}")


# Mots de passe : longueur minimale (module auth_password_policy).
setting('PASSWORD_MIN_LENGTH', 'auth_password_policy.minlength')
# Sessions : déconnexion après une inactivité (en heures dans .env, en secondes pour Odoo ; défaut Odoo : 7 jours).
setting('SESSION_MAX_INACTIVITY_HOURS', 'sessions.max_inactivity_seconds', lambda hours: int(float(hours) * 3600))
# Connexion : blocage temporaire après des échecs répétés (protection contre les essais de mots de passe).
setting('LOGIN_COOLDOWN_AFTER', 'base.login_cooldown_after')
setting('LOGIN_COOLDOWN_DURATION', 'base.login_cooldown_duration')
# Double authentification obligatoire (module auth_totp_mail) : vide = au choix de chaque utilisateur,
# employee_required = tous les utilisateurs internes. Exige un serveur de courriel sortant configuré.
policy = os.environ.get('TOTP_POLICY', '').strip()
if policy not in ('', 'employee_required', 'all_required'):
    raise SystemExit(f'TOTP_POLICY inconnu : {policy}')
ICP.set_str('auth_totp.policy', policy or None)
print(f"auth_totp.policy = {policy or 'non imposée'}")
env.cr.commit()  # noqa: F821
