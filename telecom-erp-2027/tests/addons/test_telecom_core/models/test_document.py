from odoo import fields, models


class TestTelecomDocument(models.Model):
    """Document factice utilisant les trois mixins du socle (référence, workflow, audit)."""
    _name = 'test.telecom.document'
    _inherit = ['telecom.reference.mixin', 'telecom.workflow.mixin']
    _description = 'Document de test ERP Télécom'

    _telecom_sequence_code = 'test.telecom.document'
    _telecom_sequence_date_field = 'date'
    _telecom_audit_fields = ('name', 'amount')
    _telecom_state_transitions = {
        'draft': ('declared', 'cancelled'),
        'declared': ('validated', 'draft'),
        'validated': ('invoiced', 'declared'),
        'cancelled': ('draft',),
    }
    _telecom_locked_states = ('invoiced', 'cancelled')
    _telecom_locked_writable_fields = ('note',)
    _telecom_deletable_states = ('draft',)

    name = fields.Char(required=True)
    date = fields.Date(default=fields.Date.context_today)
    amount = fields.Float()
    note = fields.Text()
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('declared', 'Déclaré'),
        ('validated', 'Validé'),
        ('invoiced', 'Facturé'),
        ('cancelled', 'Annulé'),
    ], default='draft', required=True)


class TestTelecomPartialDocument(models.Model):
    """Document factice pour les options des mixins utilisées sur les modèles natifs d'Odoo :
    champ d'état renommé, verrouillage limité à certains champs, numérotation conditionnelle."""
    _name = 'test.telecom.partial.document'
    _inherit = ['telecom.reference.mixin', 'telecom.workflow.mixin']
    _description = 'Document de test ERP Télécom (options)'

    _telecom_sequence_code = 'test.telecom.document'
    _telecom_state_field = 'telecom_state'
    _telecom_state_transitions = {'draft': ('done',)}
    _telecom_locked_states = ('done',)
    _telecom_locked_fields = ('amount',)

    reference = fields.Char(default=False)
    name = fields.Char(required=True)
    numbered = fields.Boolean()
    amount = fields.Float()
    description = fields.Text()
    telecom_state = fields.Selection([('draft', 'Brouillon'), ('done', 'Terminé')],
                                     default='draft', required=True)

    def _telecom_reference_required(self, vals):
        return bool(vals.get('numbered'))
