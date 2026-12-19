from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import TelecomProjectCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomSiteIntervention(TelecomProjectCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.affair = cls.create_affair('Affaire sites')
        cls.other_affair = cls.create_affair('Autre affaire')
        cls.site = cls.env['telecom.project.site'].create({
            'project_id': cls.affair.id, 'code': 'pm-001', 'name': 'Point de mutualisation 1',
            'city': 'Marseille', 'latitude': 43.2965, 'longitude': 5.3698})

    def test_site_rules(self):
        Site = self.env['telecom.project.site']
        self.assertEqual(self.site.code, 'PM-001')
        self.assertEqual(self.site.agency_id, self.mrs)
        self.assertEqual(self.site.display_name, '[PM-001] Point de mutualisation 1')
        Site.create({'project_id': self.other_affair.id, 'code': 'PM-001', 'name': 'Même code, autre affaire'})
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            Site.create({'project_id': self.affair.id, 'code': 'PM-001', 'name': 'Doublon'})
        standard = self.env['project.project'].create({'name': 'Projet standard'})
        with self.assertRaises(ValidationError):
            Site.create({'project_id': standard.id, 'code': 'X', 'name': 'Hors affaire'})
        with self.assertRaises(ValidationError):
            Site.create({'project_id': self.affair.id, 'code': 'GPS', 'name': 'GPS faux', 'latitude': 120.0})
        self.affair.invalidate_recordset()
        self.assertEqual(self.affair.telecom_site_count, 1)

    def test_intervention_needs_responsible(self):
        Task = self.env['project.task']
        with self.assertRaises(ValidationError):
            Task.create({'name': 'Sans responsable', 'project_id': self.affair.id})
        by_tech = Task.create({'name': 'Raccordement', 'project_id': self.affair.id,
                               'telecom_site_id': self.site.id, 'telecom_technician_id': self.tech_employee.id})
        by_team = Task.create({'name': 'Tirage câble', 'project_id': self.affair.id, 'telecom_team_id': self.team.id})
        self.assertTrue(by_tech.telecom_is_intervention and by_team.telecom_is_intervention)
        self.assertEqual(by_tech.telecom_agency_id, self.mrs)
        self.assertEqual(self.site.task_count, 1)
        with self.assertRaises(ValidationError):
            by_tech.telecom_technician_id = False
        # Tâche administrative d'une affaire : pas une intervention.
        admin_task = Task.create({'name': 'Dossier administratif', 'project_id': self.affair.id,
                                  'telecom_is_intervention': False})
        self.assertTrue(admin_task.telecom_is_affair)
        # Tâche d'un projet standard : rien d'imposé.
        standard = self.env['project.project'].create({'name': 'Projet standard'})
        free_task = Task.create({'name': 'Tâche libre', 'project_id': standard.id})
        self.assertFalse(free_task.telecom_is_intervention or free_task.telecom_agency_id)
        with self.assertRaises(ValidationError):
            free_task.write({'telecom_is_intervention': True, 'telecom_technician_id': self.tech_employee.id})

    def test_site_must_belong_to_task_affair(self):
        other_site = self.env['telecom.project.site'].create({
            'project_id': self.other_affair.id, 'code': 'S-2', 'name': 'Site autre affaire'})
        with self.assertRaises(ValidationError):
            self.env['project.task'].create({
                'name': 'Mauvais site', 'project_id': self.affair.id, 'telecom_site_id': other_site.id,
                'telecom_technician_id': self.tech_employee.id})

    def test_team_leader_is_member(self):
        with self.assertRaises(ValidationError):
            self.team.member_ids = [(3, self.tech_employee.id)]
        with self.assertRaises(ValidationError):
            self.env['telecom.team'].create({'name': 'Équipe direction', 'agency_id': self.dir_sud.id})
