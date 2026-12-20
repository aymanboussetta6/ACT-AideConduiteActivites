from odoo import fields, models

from ..models.telecom_production_rejection import REJECTION_ORIGINS


class TelecomProductionRejectWizard(models.TransientModel):
    _name = 'telecom.production.reject.wizard'
    _description = 'Rejet de déclarations de production'

    production_ids = fields.Many2many('telecom.production', string='Déclarations', required=True)
    origin = fields.Selection(REJECTION_ORIGINS, string='Origine', required=True, default='internal')
    reason_id = fields.Many2one('telecom.production.rejection.reason', string='Motif', required=True)
    comment = fields.Text(string='Commentaire', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.production_ids._telecom_reject(self.origin, self.reason_id, self.comment)
        return {'type': 'ir.actions.act_window_close'}


class TelecomProductionAcceptWizard(models.TransientModel):
    _name = 'telecom.production.accept.wizard'
    _description = 'Acceptation client de déclarations de production'

    production_ids = fields.Many2many('telecom.production', string='Déclarations', required=True)
    date = fields.Date(string="Date d'acceptation", required=True, default=fields.Date.context_today)
    reference = fields.Char(string='Référence', help="Référence de l'acceptation : bon, courriel, PV de réception…")
    proof = fields.Binary(string='Pièce justificative')
    proof_name = fields.Char(string='Nom du fichier')
    comment = fields.Text(string='Commentaire')

    def action_confirm(self):
        self.ensure_one()
        self.production_ids._telecom_accept(self.date, reference=self.reference, proof=self.proof,
                                            proof_name=self.proof_name, comment=self.comment)
        return {'type': 'ir.actions.act_window_close'}
