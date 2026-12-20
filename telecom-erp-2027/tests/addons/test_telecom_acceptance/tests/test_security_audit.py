"""Recette sécurité (phase 8) : contrôles systématiques sur tous les modèles et champs des modules ERP Télécom."""
from odoo.addons.telecom_billing.tests.common import TelecomBillingCase
from odoo.exceptions import AccessError
from odoo.tests import tagged

# Champs montants lisibles par un technicien, chacun justifié. Toute autre exposition fait échouer la recette.
TECHNICIAN_MONETARY_ALLOWED = set()


@tagged('post_install', '-at_install', 'telecom', 'telecom_acceptance')
class TestTelecomSecurityAudit(TelecomBillingCase):

    def telecom_models(self):
        """Modèles stockés créés par les modules ERP Télécom (hors modules de test)."""
        result = self.env['ir.model']
        for model in self.env['ir.model'].search([('abstract', '=', False)]):
            Model = self.env.get(model.model)
            if Model is None or not Model._auto:
                continue
            module = Model._original_module or ''
            if module.startswith('telecom_'):
                result |= model
        return result

    def test_every_model_has_access_rules(self):
        """Aucun modèle ERP Télécom sans ligne de droits : sinon seul le superutilisateur y accède (ou Odoo
        l'ouvre à tous selon la version) ; chaque modèle doit être explicitement réservé à des groupes."""
        models = self.telecom_models()
        self.assertGreater(len(models), 30)
        Access = self.env['ir.access'].sudo()
        missing = [model.model for model in models if not Access.search_count([
            ('model_id', '=', model.id), ('group_id', '!=', False)])]
        self.assertFalse(missing, f'modèles sans droits par groupe : {missing}')

    def test_no_model_open_to_everyone(self):
        """Une ligne de droits sans groupe est une restriction ; aucun modèle ERP Télécom n'est accordé aux
        utilisateurs portail ou publics."""
        external = self.env.ref('base.group_portal') | self.env.ref('base.group_public')
        lines = self.env['ir.access'].sudo().search([
            ('model_id', 'in', self.telecom_models().ids), ('group_id', 'in', external.ids)])
        self.assertFalse(lines.mapped('name'))

    def visible_amounts(self, user):
        """Champs montants définis par les modules ERP Télécom et lisibles par l'utilisateur."""
        visible = []
        for model in self.env['ir.model'].search([('abstract', '=', False), ('transient', '=', False)]):
            Model = self.env.get(model.model)
            if Model is None or not Model._auto:
                continue
            Model = Model.with_user(user)
            if not Model.has_access('read'):
                continue
            for name, description in Model.fields_get(attributes=['type']).items():
                field = Model._fields[name]
                if description['type'] == 'monetary' and any(
                        (module or '').startswith('telecom_') for module in field._modules):
                    visible.append((model.model, name))
        return visible

    def test_technician_sees_no_amounts(self):
        """Un technicien ne voit aucun montant, coût, prix ou marge (RG-33, RG-36, RG-44)."""
        exposed = [amount for amount in self.visible_amounts(self.user_tech_mrs)
                   if amount not in TECHNICIAN_MONETARY_ALLOWED]
        self.assertFalse(exposed, f'montants visibles par un technicien : {exposed}')
        # Témoin : le contrôle voit bien les montants d'un responsable d'affaires.
        pm_amounts = self.visible_amounts(self.user_pm_mrs)
        self.assertIn(('project.project', 'telecom_margin_accepted'), pm_amounts)
        self.assertIn(('telecom.production', 'amount_validated'), pm_amounts)

    def test_sensitive_models_are_reserved(self):
        """Coûts horaires, exports comptables, configuration des échanges, journal d'audit : hors de portée des
        techniciens et des responsables d'affaires selon le cas."""
        cases = {
            'telecom.employee.cost': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.accounting.export': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.cost.entry': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.connector': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.import.batch': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.audit.log': (self.user_tech_mrs, self.user_pm_mrs),
            'telecom.margin.snapshot': (self.user_tech_mrs,),
        }
        for model, users in cases.items():
            for user in users:
                with self.subTest(model=model, user=user.login), self.assertRaises(AccessError):
                    self.env[model].with_user(user).search([], limit=1)

    def test_audit_log_is_append_only(self):
        log = self.env['telecom.audit.log'].search([], limit=1)
        self.assertTrue(log)
        for user in (self.user_management, self.user_admin):
            with self.subTest(user=user.login):
                with self.assertRaises((AccessError, Exception)):
                    log.with_user(user).write({'comment': 'modifié'})
                with self.assertRaises((AccessError, Exception)):
                    log.with_user(user).unlink()
