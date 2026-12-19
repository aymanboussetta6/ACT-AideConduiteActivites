from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TelecomAgencyMixin(models.AbstractModel):
    """Agence et centre de coûts d'un document métier.

    * agence proposée par défaut : l'agence par défaut de l'utilisateur ;
    * centre de coûts : conservé s'il appartient à l'agence, sinon remplacé par le centre unique de
      l'agence s'il n'y en a qu'un, sinon vidé ;
    * contrainte : le centre de coûts appartient à l'agence du document.

    Visibilité par agence : chaque modèle déclare ses lignes dans ``security/ir.access.csv`` ::

        access_<m>_user,…,<m>,telecom_core.group_telecom_user,crud,
            "[('agency_id', 'child_of', user.telecom_agency_ids.ids)]"
        access_<m>_management,…,<m>,telecom_core.group_telecom_management,crud,

    (une direction autorisée donne accès à toutes les agences qui lui sont rattachées).
    """
    _name = 'telecom.agency.mixin'
    _description = 'Mixin agence et centre de coûts'

    agency_id = fields.Many2one(
        'telecom.agency', string='Agence', index=True, ondelete='restrict',
        domain="[('kind', '=', 'agency')]",
        default=lambda self: self.env.user.telecom_agency_id,
    )
    cost_center_id = fields.Many2one(
        'telecom.cost.center', string='Centre de coûts', index=True, ondelete='restrict',
        compute='_compute_cost_center_id', store=True, readonly=False, precompute=True,
        domain="[('agency_id', '=', agency_id)]",
    )

    @api.depends('agency_id')
    def _compute_cost_center_id(self):
        for record in self:
            if record.cost_center_id and record.cost_center_id.agency_id == record.agency_id:
                continue
            centers = record.agency_id.cost_center_ids if record.agency_id else self.env['telecom.cost.center']
            record.cost_center_id = centers if len(centers) == 1 else False

    def write(self, vals):
        result = super().write(vals)
        if 'agency_id' in vals:
            # Odoo contrôle les droits d'écriture avant la modification : on vérifie aussi que le document
            # reste dans une agence autorisée (interdit de « déplacer » un document hors de son périmètre).
            self.check_access('write')
        return result

    @api.constrains('agency_id', 'cost_center_id')
    def _check_agency_cost_center(self):
        for record in self:
            if record.agency_id and record.agency_id.kind != 'agency':
                raise ValidationError(self.env._(
                    '%(record)s : choisir une agence, pas une direction.', record=record.display_name))
            if record.cost_center_id and record.cost_center_id.agency_id != record.agency_id:
                raise ValidationError(self.env._(
                    '%(record)s : le centre de coûts %(center)s n’appartient pas à l’agence %(agency)s.',
                    record=record.display_name,
                    center=record.cost_center_id.display_name,
                    agency=record.agency_id.display_name or '-',
                ))
