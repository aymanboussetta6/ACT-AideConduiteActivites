from odoo import api, models
from odoo.exceptions import UserError

CTX_TRANSITION = 'telecom_workflow_transition'


class TelecomWorkflowMixin(models.AbstractModel):
    """Statuts communs et règles de gestion des workflows ERP Télécom.

    Le modèle qui hérite de ce mixin définit un champ ``state`` (Selection) et ::

        _telecom_state_transitions = {
            'draft': ('declared', 'cancelled'),
            'declared': ('validated', 'draft'),
            'validated': ('invoiced',),
        }
        _telecom_initial_states = ('draft',)          # états autorisés à la création
        _telecom_locked_states = ('invoiced',)        # plus aucune modification métier
        _telecom_locked_writable_fields = ('note',)   # champs encore modifiables une fois verrouillé
        _telecom_deletable_states = ('draft',)        # suppression autorisée seulement dans ces états

    Options pour les modèles natifs d'Odoo étendus (``project.project`` par exemple) ::

        _telecom_state_field = 'telecom_state'        # nom du champ d'état (``state`` par défaut)
        _telecom_locked_fields = ('name', 'partner_id')  # verrouiller seulement ces champs
                                                      # (None : tous les champs sauf les champs autorisés)

    Règles appliquées :

    * le champ ``state`` ne change que par :meth:`telecom_set_state` (jamais par une écriture directe) ;
    * seules les transitions déclarées sont permises ;
    * chaque transition est historisée dans le journal d'audit, avec un commentaire facultatif ;
    * un enregistrement dans un état verrouillé ne peut plus être modifié ni supprimé.
    """
    _name = 'telecom.workflow.mixin'
    _inherit = ['telecom.audit.mixin']
    _description = 'Mixin de workflow ERP Télécom'

    _telecom_state_field = 'state'
    _telecom_state_transitions = {}
    _telecom_locked_fields = None
    _telecom_initial_states = ('draft',)
    _telecom_locked_states = ()
    _telecom_locked_writable_fields = ()
    _telecom_deletable_states = ('draft',)

    def _telecom_state(self):
        self.ensure_one()
        return self[self._telecom_state_field]

    def _telecom_state_label(self, state):
        field = self._fields[self._telecom_state_field]
        return dict(field._description_selection(self.env)).get(state, state or '')

    def _telecom_check_transition(self, new_state):
        for record in self:
            allowed = self._telecom_state_transitions.get(record._telecom_state(), ())
            if new_state not in allowed:
                raise UserError(self.env._(
                    "%(record)s : passage de « %(old)s » à « %(new)s » non autorisé.",
                    record=record.display_name,
                    old=self._telecom_state_label(record._telecom_state()),
                    new=self._telecom_state_label(new_state),
                ))

    def telecom_set_state(self, new_state, comment=None):
        """Change l'état des enregistrements en vérifiant le workflow, et l'historise."""
        if not self:
            return True
        self._telecom_check_transition(new_state)
        fname = self._telecom_state_field
        changes = {
            record.id: [(fname, self._telecom_state_label(record._telecom_state()),
                         self._telecom_state_label(new_state))]
            for record in self
        }
        self.with_context(**{CTX_TRANSITION: True}).write({fname: new_state})
        self.env['telecom.audit.log']._log(self, 'state', changes=changes, comment=comment)
        return True

    @api.model_create_multi
    def create(self, vals_list):
        fname = self._telecom_state_field
        default_state = self._fields[fname].default
        for vals in vals_list:
            state = vals.get(fname) or (default_state(self) if callable(default_state) else default_state)
            if state not in self._telecom_initial_states:
                raise UserError(self.env._(
                    "Un enregistrement ne peut pas être créé dans l'état « %(state)s ».",
                    state=self._telecom_state_label(state),
                ))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get(CTX_TRANSITION):
            if self._telecom_state_field in vals:
                raise UserError(self.env._(
                    "L'état ne peut être modifié que par les actions du workflow."))
            if self._telecom_locked_states:
                forbidden = set(vals) - set(self._telecom_locked_writable_fields)
                if self._telecom_locked_fields is not None:
                    forbidden &= set(self._telecom_locked_fields)
                locked = self.filtered(lambda r: r._telecom_state() in self._telecom_locked_states)
                if locked and forbidden:
                    raise UserError(self.env._(
                        "%(record)s est à l'état « %(state)s » : il ne peut plus être modifié.",
                        record=locked[0].display_name,
                        state=self._telecom_state_label(locked[0]._telecom_state()),
                    ))
        return super().write(vals)

    def unlink(self):
        not_deletable = self.filtered(lambda r: r._telecom_state() not in self._telecom_deletable_states)
        if not_deletable:
            raise UserError(self.env._(
                "%(record)s est à l'état « %(state)s » : il ne peut pas être supprimé.",
                record=not_deletable[0].display_name,
                state=self._telecom_state_label(not_deletable[0]._telecom_state()),
            ))
        return super().unlink()
