from odoo import fields, models


class TelecomExternalReference(models.Model):
    """Identifiant d'un enregistrement dans un système externe : base de la détection des doublons et des mises à
    jour (un enregistrement déjà importé n'est jamais recréé)."""
    _name = 'telecom.external.reference'
    _description = 'Identifiant externe'
    _order = 'connector_id, external_key'

    connector_id = fields.Many2one('telecom.connector', string='Connecteur', required=True, ondelete='restrict',
                                   index=True)
    external_key = fields.Char(string='Clé externe', required=True, index=True)
    res_model = fields.Char(string='Modèle', required=True)
    res_id = fields.Many2oneReference(string='Enregistrement', model_field='res_model', required=True)
    batch_id = fields.Many2one('telecom.import.batch', string='Créé par l’import', readonly=True)

    _key_unique = models.Constraint('UNIQUE(connector_id, res_model, external_key)',
                                    'Cette clé externe est déjà enregistrée pour ce connecteur.')

    def _record(self):
        self.ensure_one()
        return self.env[self.res_model].browse(self.res_id).exists()
