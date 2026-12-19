from odoo import api, fields, models
from odoo.exceptions import UserError


class TelecomReferenceMixin(models.AbstractModel):
    """Numérotation automatique et unique par séquence (``ir.sequence``).

    Le modèle définit ``_telecom_sequence_code`` (code de la séquence, créée dans les données
    du module, par exemple préfixe ``NGT-%(year)s-`` et 4 chiffres -> ``NGT-2027-0001``).
    Facultatif : ``_telecom_sequence_date_field`` pour numéroter selon une date métier
    (l'année de la commande par exemple) plutôt que la date du jour.

    Sur un modèle natif dont seuls certains enregistrements sont numérotés (les projets qui sont des
    affaires par exemple), redéfinir :meth:`_telecom_reference_required` et mettre ``default=False``
    sur le champ ``reference``.
    """
    _name = 'telecom.reference.mixin'
    _description = 'Mixin de numérotation ERP Télécom'

    _telecom_sequence_code = None
    _telecom_sequence_date_field = None

    reference = fields.Char(string='Référence', readonly=True, copy=False, index=True,
                            default='/')

    _telecom_reference_unique = models.Constraint(
        'UNIQUE(reference)',
        'Cette référence existe déjà.',
    )

    @api.model
    def _telecom_reference_required(self, vals):
        """Indique si l'enregistrement créé avec ces valeurs reçoit une référence."""
        return True

    def _telecom_next_reference(self, vals):
        if not self._telecom_sequence_code:
            raise UserError(self.env._("Aucune séquence n'est définie pour %(model)s.", model=self._description))
        seq_date = None
        if self._telecom_sequence_date_field and vals.get(self._telecom_sequence_date_field):
            seq_date = fields.Date.to_date(vals[self._telecom_sequence_date_field])
        reference = self.env['ir.sequence'].next_by_code(self._telecom_sequence_code, sequence_date=seq_date)
        if not reference:
            raise UserError(self.env._(
                "La séquence « %(code)s » est introuvable : vérifier la configuration.",
                code=self._telecom_sequence_code,
            ))
        return reference

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', '/') in ('/', False, '') and self._telecom_reference_required(vals):
                vals['reference'] = self._telecom_next_reference(vals)
        return super().create(vals_list)
