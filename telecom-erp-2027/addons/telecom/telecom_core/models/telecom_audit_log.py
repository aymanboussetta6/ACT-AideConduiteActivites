from odoo import api, fields, models
from odoo.exceptions import UserError

OPERATIONS = [
    ('create', 'Création'),
    ('write', 'Modification'),
    ('unlink', 'Suppression'),
    ('state', "Changement d'état"),
    ('other', 'Autre'),
]


class TelecomAuditLog(models.Model):
    """Journal d'audit inaltérable.

    Une ligne par événement (création, suppression, changement d'état) ou par champ modifié.
    Les lignes ne peuvent être ni modifiées ni supprimées par l'ORM : elles sont créées
    uniquement par ``telecom.audit.mixin`` et ``telecom.workflow.mixin`` (en sudo).
    """
    _name = 'telecom.audit.log'
    _description = "Journal d'audit"
    _order = 'date desc, id desc'
    _rec_name = 'record_name'

    date = fields.Datetime(string='Date', required=True, readonly=True, index=True,
                           default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Utilisateur', readonly=True, index=True,
                              ondelete='set null')
    user_login = fields.Char(string='Identifiant', readonly=True,
                             help="Identifiant de l'utilisateur au moment de l'opération "
                                  "(conservé si l'utilisateur est supprimé).")
    model = fields.Char(string='Modèle technique', required=True, readonly=True, index=True)
    model_description = fields.Char(string='Objet', readonly=True)
    res_id = fields.Many2oneReference(string='ID enregistrement', model_field='model', readonly=True, index=True)
    record_name = fields.Char(string='Enregistrement', readonly=True)
    operation = fields.Selection(OPERATIONS, string='Opération', required=True, readonly=True, index=True)
    field_name = fields.Char(string='Champ technique', readonly=True)
    field_description = fields.Char(string='Champ', readonly=True)
    old_value = fields.Text(string='Ancienne valeur', readonly=True)
    new_value = fields.Text(string='Nouvelle valeur', readonly=True)
    comment = fields.Text(string='Commentaire', readonly=True)

    @api.model
    def _log(self, records, operation, changes=None, comment=None):
        """Enregistre un événement pour chaque enregistrement de ``records``.

        :param changes: dict {id_enregistrement: [(nom_champ, ancienne, nouvelle), ...]} ;
                        une ligne par champ modifié. Sans ``changes`` : une ligne par enregistrement.
        """
        if not records:
            return self.browse()
        user = self.env.user
        base = {
            'user_id': user.id,
            'user_login': user.login,
            'model': records._name,
            'model_description': records._description,
            'operation': operation,
            'comment': comment,
        }
        vals_list = []
        for record in records:
            common = dict(base, res_id=record.id, record_name=record.display_name)
            record_changes = (changes or {}).get(record.id)
            if record_changes:
                for fname, old, new in record_changes:
                    field = records._fields.get(fname)
                    vals_list.append(dict(
                        common,
                        field_name=fname,
                        field_description=field.string if field else fname,
                        old_value=old,
                        new_value=new,
                    ))
            elif changes is None:
                vals_list.append(common)
        return self.sudo().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._("Le journal d'audit ne peut pas être modifié."))

    def unlink(self):
        raise UserError(self.env._("Le journal d'audit ne peut pas être supprimé."))

    def action_open_record(self):
        self.ensure_one()
        record = self.env[self.model].browse(self.res_id).exists() if self.model in self.env else None
        if not record:
            raise UserError(self.env._("L'enregistrement n'existe plus."))
        return {
            'type': 'ir.actions.act_window',
            'res_model': self.model,
            'res_id': self.res_id,
            'view_mode': 'form',
            'target': 'current',
        }
