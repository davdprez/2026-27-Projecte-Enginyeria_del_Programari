"""
INTEGRATION TESTS - Fluxos complets contra SQLite real (base de dades ":memory:").
Execució:  python -m unittest tests.test_integration -v
"""
import unittest

from controller.controllers import (
    AlertController, FamilyNotifier, SocialGroupController, UserController,
)
from model.database import DatabaseConnection
from model.entities import ROLE_RELATIVE, ROLE_SENIOR, SeniorLifeError
from model.repositories import (
    SQLiteAlertRepository, SQLiteSocialGroupRepository, SQLiteUserRepository,
)


class TestIntegration(unittest.TestCase):
    def setUp(self):
        DatabaseConnection.reset_instance()                  # BD nova per a cada test
        self.db = DatabaseConnection.get_instance(":memory:")
        self.user_repo = SQLiteUserRepository(self.db)
        self.group_repo = SQLiteSocialGroupRepository(self.db)
        self.alert_repo = SQLiteAlertRepository(self.db)
        self.users = UserController(self.user_repo)
        self.groups = SocialGroupController(self.group_repo, self.user_repo)
        self.alerts = AlertController(self.alert_repo, self.user_repo)

    def tearDown(self):
        DatabaseConnection.reset_instance()

    def test_singleton_retorna_sempre_la_mateixa_instancia(self):
        self.assertIs(self.db, DatabaseConnection.get_instance())
        with self.assertRaises(RuntimeError):
            DatabaseConnection(":memory:")   # no es pot instanciar directament

    def test_flux_cu03_complet(self):
        # 1. Registrar persona gran
        david = self.users.register(ROLE_SENIOR, "David Pérez", "david@x.com", "secret123")
        self.assertIsNotNone(david.id)

        # 2. Crear grups
        self.groups.create_group("Club de Passejades del Parc", "Passejada suau pel parc",
                                 "Passejades", "Dimarts, 10:00h", 5)
        self.groups.create_group("Tertúlia de Lectura i Café", "Llibres i cafè",
                                 "Lectura", "Dimecres, 17:00h", 5)

        # 3. Cercar (amb resultats i sense)
        trobats = self.groups.search_groups(keyword="CAFÈ")   # majúscules/accents
        self.assertEqual([g.name for g in trobats], ["Tertúlia de Lectura i Café"])
        self.assertEqual(self.groups.search_groups(keyword="ioga"), [])

        # 4. Unir-se
        msg = self.groups.join_group(david.id, trobats[0].id)
        self.assertIn("correctament", msg)

        # 5. Comprovar la persistència directament a la BD
        fila = self.db.connection.execute(
            "SELECT COUNT(*) AS total FROM group_members WHERE group_id = ? AND user_id = ?",
            (trobats[0].id, david.id)).fetchone()
        self.assertEqual(fila["total"], 1)

        # 6. Un repositori nou sobre la mateixa BD veu les mateixes dades
        altre_repo = SQLiteSocialGroupRepository(self.db)
        self.assertTrue(altre_repo.is_member(trobats[0].id, david.id))
        self.assertEqual(altre_repo.count_members(trobats[0].id), 1)

        # 7. Duplicat rebutjat i no s'ha creat cap fila nova
        with self.assertRaises(SeniorLifeError):
            self.groups.join_group(david.id, trobats[0].id)
        self.assertEqual(altre_repo.count_members(trobats[0].id), 1)

    def test_grup_ple_amb_sqlite(self):
        grup = self.groups.create_group("Manualitats", "Pintura", "Manualitats", "Dilluns", 1)
        s1 = self.users.register(ROLE_SENIOR, "A", "a@x.com", "secret123")
        s2 = self.users.register(ROLE_SENIOR, "B", "b@x.com", "secret123")
        self.groups.join_group(s1.id, grup.id)
        with self.assertRaises(SeniorLifeError):
            self.groups.join_group(s2.id, grup.id)

    def test_flux_sos_complet(self):
        david = self.users.register(ROLE_SENIOR, "David", "david@x.com", "secret123")
        self.users.register(ROLE_RELATIVE, "Maria", "maria@x.com", "secret123",
                            linked_senior_id=david.id)
        notifier = FamilyNotifier(self.user_repo)
        self.alerts.subscribe(notifier)

        alert = self.alerts.trigger_sos(david.id)

        # Alerta guardada a la BD
        fila = self.db.connection.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert.id,)).fetchone()
        self.assertEqual(fila["senior_id"], david.id)
        self.assertEqual(fila["status"], "activa")
        self.assertEqual(len(self.alert_repo.list_by_senior(david.id)), 1)

        # Familiar notificat (el familiar es recupera des de SQLite)
        self.assertEqual(len(notifier.messages), 1)
        self.assertIn("Maria", notifier.messages[0])


if __name__ == "__main__":
    unittest.main()
