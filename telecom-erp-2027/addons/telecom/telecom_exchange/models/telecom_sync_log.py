from odoo import api, fields, models
from odoo.exceptions import UserError


class TelecomSyncLog(models.Model):
    """Historique des échanges (aperçu, intégration, échec, export) : jamais modifié ni supprimé."""
    _name = 'telecom.sync.log'
    _description = 'Historique des échanges'
    _order = 'id desc'

    date = fields.Datetime(string='Date', required=True, default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one('res.users', string='Utilisateur', required=True, default=lambda s: s.env.user,
                              readonly=True)
    connector_id = fields.Many2one('telecom.connector', string='Connecteur', readonly=True, index=True,
                                   ondelete='restrict')
    import_batch_id = fields.Many2one('telecom.import.batch', string='Import', readonly=True, index=True,
                                      ondelete='restrict')
    export_batch_id = fields.Many2one('telecom.export.batch', string='Export', readonly=True, index=True,
                                      ondelete='restrict')
    operation = fields.Selection([
        ('upload', 'Dépôt du fichier'),
        ('preview', 'Prévisualisation'),
        ('import', 'Intégration'),
        ('failure', 'Échec de l’intégration'),
        ('cancel', 'Annulation'),
        ('export', 'Export'),
    ], string='Opération', required=True, readonly=True)
    result = fields.Selection([('success', 'Réussi'), ('warning', 'Avec réserves'), ('failure', 'Échec')],
                              string='Résultat', required=True, readonly=True)
    message = fields.Text(string='Détail', readonly=True)

    @api.model
    def _log(self, operation, result, message, connector=None, import_batch=None, export_batch=None):
        return self.sudo().create({
            'operation': operation, 'result': result, 'message': message,
            'connector_id': connector.id if connector else False,
            'import_batch_id': import_batch.id if import_batch else False,
            'export_batch_id': export_batch.id if export_batch else False,
        })

    def write(self, vals):
        raise UserError(self.env._('L’historique des échanges ne se modifie pas.'))

    def unlink(self):
        raise UserError(self.env._('L’historique des échanges ne se supprime pas.'))
