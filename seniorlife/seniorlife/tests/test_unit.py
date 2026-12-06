"""
UNIT TESTS - Proven la lògica de forma aïllada amb repositoris InMemory
(sense base de dades). Execució:  python -m unittest tests.test_unit -v
"""
import unittest

from controller.controllers import (
    AlertController, FamilyNotifier, SocialGroupController, UserController,
)
from model.entities import (
    ROLE_DOCTOR, ROLE_FINANCE, ROLE_RELATIVE, ROLE_SENIOR,
    Doctor, Finance, Relative, Senior, SeniorLifeError,
)
from model.interfaces import IAlertObserver
from model.repositories import (
    InMemoryAlertRepository, InMemorySocialGroupRepository, InMemoryUserRepository,
)
from model.user_factory import UserFactory


class FakeObserver(IAlertObserver):
    """Observador de prova: simplement guarda el que rep."""
    def __init__(self):
        self.received = []

    def notify(self, alert, senior):
        self.received.append((alert, senior))


class BaseTestCase(unittest.TestCase):
    def setUp(self):
        self.user_repo = InMemoryUserRepository()
        self.group_repo = InMemorySocialGroupRepository()
        self.alert_repo = InMemoryAlertRepository()
        self.users = UserController(self.user_repo)
        self.groups = SocialGroupController(self.group_repo, self.user_repo)
        self.alerts = AlertController(self.alert_repo, self.user_repo)
        self.senior = self.users.register(ROLE_SENIOR, "David", "david@x.com", "secret123")


class TestUserFactory(unittest.TestCase):
    def test_crea_cada_rol(self):
        casos = [(ROLE_SENIOR, Senior), (ROLE_RELATIVE, Relative),
                 (ROLE_DOCTOR, Doctor), (ROLE_FINANCE, Finance)]
        for role, classe in casos:
            user = UserFactory.create(role, "Nom", "a@x.com", "hash")
            self.assertIsInstance(user, classe)
            self.assertEqual(user.role, role)

    def test_rol_invalid(self):
        with self.assertRaises(SeniorLifeError) as ctx:
            UserFactory.create("administrador", "Nom", "a@x.com", "hash")
        self.assertIn("Rol no vàlid", str(ctx.exception))

    def test_nom_buit(self):
        with self.assertRaises(SeniorLifeError):
            UserFactory.create(ROLE_SENIOR, "  ", "a@x.com", "hash")


class TestUserController(BaseTestCase):
    def test_correu_duplicat(self):
        with self.assertRaises(SeniorLifeError):
            self.users.register(ROLE_SENIOR, "Altre", "david@x.com", "secret123")

    def test_contrasenya_curta(self):
        with self.assertRaises(SeniorLifeError):
            self.users.register(ROLE_SENIOR, "Pau", "pau@x.com", "123")

    def test_login(self):
        self.assertEqual(self.users.login("david@x.com", "secret123").id, self.senior.id)
        with self.assertRaises(SeniorLifeError):
            self.users.login("david@x.com", "incorrecta")


class TestCU03(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.passejades = self.groups.create_group(
            "Club de Passejades", "Passejada pel parc", "Passejades", "Dimarts, 10:00h", 2)

    def test_cerca_sense_resultats_retorna_llista_buida(self):
        self.assertEqual(self.groups.search_groups(keyword="ioga"), [])

    def test_cerca_per_paraula_clau_i_categoria(self):
        self.assertEqual(len(self.groups.search_groups(keyword="parc")), 1)
        self.assertEqual(len(self.groups.search_groups(category="Passejades")), 1)
        self.assertEqual(self.groups.search_groups(category="Lectura"), [])

    def test_unir_se_correctament(self):
        msg = self.groups.join_group(self.senior.id, self.passejades.id)
        self.assertIn("T'has unit al grup correctament", msg)
        self.assertTrue(self.group_repo.is_member(self.passejades.id, self.senior.id))

    def test_no_permet_inscripcio_duplicada(self):
        self.groups.join_group(self.senior.id, self.passejades.id)
        with self.assertRaises(SeniorLifeError) as ctx:
            self.groups.join_group(self.senior.id, self.passejades.id)
        self.assertIn("Ja estàs inscrit", str(ctx.exception))
        self.assertEqual(self.group_repo.count_members(self.passejades.id), 1)

    def test_no_permet_inscripcio_sense_places(self):
        for i in range(2):   # omplim les 2 places
            altre = self.users.register(ROLE_SENIOR, f"S{i}", f"s{i}@x.com", "secret123")
            self.groups.join_group(altre.id, self.passejades.id)
        with self.assertRaises(SeniorLifeError) as ctx:
            self.groups.join_group(self.senior.id, self.passejades.id)
        self.assertIn("no queden places", str(ctx.exception))

    def test_nomes_persones_grans(self):
        familiar = self.users.register(ROLE_RELATIVE, "Maria", "m@x.com", "secret123")
        with self.assertRaises(SeniorLifeError):
            self.groups.join_group(familiar.id, self.passejades.id)

    def test_grup_inexistent(self):
        with self.assertRaises(SeniorLifeError):
            self.groups.join_group(self.senior.id, 999)


class TestCU03Web(BaseTestCase):
    def test_search_with_status_indica_si_ja_hi_es_i_si_esta_ple(self):
        grup = self.groups.create_group("Lectura", "Llibres", "Lectura", "Dimecres", 1)
        self.groups.join_group(self.senior.id, grup.id)
        info = self.groups.search_with_status(self.senior.id, keyword="llibres")[0]
        self.assertTrue(info["joined"])
        self.assertTrue(info["full"])
        self.assertEqual(info["members"], 1)
        self.assertEqual(self.groups.search_with_status(self.senior.id, keyword="ioga"), [])


class TestSOS(BaseTestCase):
    def test_observer_rep_la_notificacio(self):
        observer = FakeObserver()
        self.alerts.subscribe(observer)
        alert = self.alerts.trigger_sos(self.senior.id)
        self.assertEqual(len(observer.received), 1)
        self.assertEqual(observer.received[0][0].id, alert.id)
        self.assertEqual(observer.received[0][1].id, self.senior.id)

    def test_observer_donat_de_baixa_no_rep_res(self):
        observer = FakeObserver()
        self.alerts.subscribe(observer)
        self.alerts.unsubscribe(observer)
        self.alerts.trigger_sos(self.senior.id)
        self.assertEqual(observer.received, [])

    def test_family_notifier_avisa_el_familiar(self):
        self.users.register(ROLE_RELATIVE, "Maria", "m@x.com", "secret123",
                            linked_senior_id=self.senior.id)
        notifier = FamilyNotifier(self.user_repo)
        self.alerts.subscribe(notifier)
        self.alerts.trigger_sos(self.senior.id)
        self.assertEqual(len(notifier.messages), 1)
        self.assertIn("Maria", notifier.messages[0])
        self.assertIn("David", notifier.messages[0])

    def test_family_notifier_bustia_per_familiar(self):
        maria = self.users.register(ROLE_RELATIVE, "Maria", "m@x.com", "secret123",
                                    linked_senior_id=self.senior.id)
        notifier = FamilyNotifier(self.user_repo)
        self.alerts.subscribe(notifier)
        self.alerts.trigger_sos(self.senior.id)
        self.assertEqual(len(notifier.messages_for(maria.id)), 1)
        self.assertEqual(notifier.messages_for(999), [])

    def test_sos_nomes_per_persones_grans(self):
        metge = self.users.register(ROLE_DOCTOR, "Dr. Valdi", "v@x.com", "secret123")
        with self.assertRaises(SeniorLifeError):
            self.alerts.trigger_sos(metge.id)


if __name__ == "__main__":
    unittest.main()
