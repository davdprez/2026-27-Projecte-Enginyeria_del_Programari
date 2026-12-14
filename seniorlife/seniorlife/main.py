"""
VIEW - Interfície per consola de SeniorLife (també fa de "composition root":
aquí es creen i es connecten tots els objectes).

Ús:
    python main.py               -> demo automàtica (recomanada per a la presentació)
    python main.py --interactiu  -> menú senzill per a una persona gran
"""
import os
import sys

from model.database import DatabaseConnection
from model.entities import CATEGORIES, ROLE_DOCTOR, ROLE_FINANCE, ROLE_RELATIVE, ROLE_SENIOR, SeniorLifeError
from model.repositories import (
    SQLiteAlertRepository, SQLiteSocialGroupRepository, SQLiteUserRepository,
)
from controller.controllers import (
    AlertController, FamilyNotifier, SocialGroupController, UserController,
)

DB_PATH = "seniorlife_demo.db"   # canvia-ho per ":memory:" si no vols cap fitxer


# ----------------------------------------------------------------------
# Vista: només imprimeix per pantalla i llegeix del teclat
# ----------------------------------------------------------------------
class ConsoleView:
    def title(self, text):
        print("\n" + "=" * 60)
        print(text)
        print("=" * 60)

    def info(self, text):
        print("  " + str(text))

    def error(self, text):
        print("  [ERROR] " + str(text))

    def show_groups(self, groups):
        if not groups:   # pantalla "No hi ha grups disponibles per a aquesta cerca"
            self.info("No hi ha grups disponibles per a aquesta cerca.")
            self.info("Prova de cercar amb un altre terme o selecciona una altra categoria.")
            return
        self.info("Grups disponibles:")
        for number, group in enumerate(groups, start=1):
            self.info(f"  {number}. {group.name} [{group.category}]")
            self.info(f"     {group.description}")
            self.info(f"     Horari: {group.schedule} | Places: {group.max_members}")

    def ask(self, question):
        return input("  " + question + " ").strip()


# ----------------------------------------------------------------------
# Muntatge de l'aplicació (injecció de dependències)
# ----------------------------------------------------------------------
class App:
    def __init__(self, db_path):
        DatabaseConnection.reset_instance()
        db = DatabaseConnection.get_instance(db_path)      # Singleton
        user_repo = SQLiteUserRepository(db)                # Repository (SQLite)
        group_repo = SQLiteSocialGroupRepository(db)
        alert_repo = SQLiteAlertRepository(db)

        self.users = UserController(user_repo)
        self.groups = SocialGroupController(group_repo, user_repo)
        self.alerts = AlertController(alert_repo, user_repo)
        self.family_notifier = FamilyNotifier(user_repo)
        self.alerts.subscribe(self.family_notifier)         # Observer


def seed_data(app):
    """Dades d'exemple tretes dels wireframes. Retorna (david, maria)."""
    david = app.users.register(ROLE_SENIOR, "David Pérez", "david@exemple.com", "david123")
    maria = app.users.register(ROLE_RELATIVE, "Maria Pérez", "maria@exemple.com", "maria123",
                               linked_senior_id=david.id)
    app.users.register(ROLE_DOCTOR, "Dr. Valdi", "valdi@exemple.com", "valdi123")
    app.users.register(ROLE_FINANCE, "Laura Costa", "laura@exemple.com", "laura123")

    app.groups.create_group("Club de Passejades del Parc",
                            "Passejada suau pel parc de la ciutat a ritme tranquil.",
                            "Passejades", "Dimarts i Dijous, 10:00h", 10)
    app.groups.create_group("Tertúlia de Lectura i Café",
                            "Comentari de llibres i novel·les recents amb un bon cafè.",
                            "Lectura", "Dimecres, 17:00h", 2)   # només 2 places (per a la demo)
    app.groups.create_group("Tarda de Jocs de Taula",
                            "Partides de parxís, dominó i cartes en bona companyia.",
                            "Jocs de taula", "Divendres, 16:30h", 8)
    return david, maria


# ----------------------------------------------------------------------
# Demo automàtica
# ----------------------------------------------------------------------
def run_demo():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)   # cada demo comença amb la BD neta
    view = ConsoleView()
    app = App(DB_PATH)

    view.title("1. Registre d'usuaris i dades d'exemple")
    david, maria = seed_data(app)
    view.info(f"Persona gran: {david.name} (id {david.id}) | Familiar vinculat: {maria.name}")
    try:
        app.users.register("administrador", "Pere", "pere@exemple.com", "pere1234")
    except SeniorLifeError as error:
        view.error(error)   # prova de la Factory amb un rol invàlid

    view.title("2. CU03 - Cerca de grups")
    view.info("Cerca 'cafè':")
    view.show_groups(app.groups.search_groups(keyword="cafè"))
    view.info("\nCerca 'ioga' (sense resultats):")
    view.show_groups(app.groups.search_groups(keyword="ioga"))
    view.info(f"\nCategoria '{CATEGORIES[0]}':")
    view.show_groups(app.groups.search_groups(category=CATEGORIES[0]))

    view.title("3. CU03 - Unir-se a un grup")
    passejades = app.groups.search_groups(category="Passejades")[0]
    view.info(app.groups.join_group(david.id, passejades.id))
    try:
        app.groups.join_group(david.id, passejades.id)   # duplicat
    except SeniorLifeError as error:
        view.error(error)
    try:
        app.groups.join_group(maria.id, passejades.id)   # rol incorrecte
    except SeniorLifeError as error:
        view.error(error)

    view.title("4. CU03 - Grup sense places")
    lectura = app.groups.search_groups(category="Lectura")[0]
    altres = [app.users.register(ROLE_SENIOR, nom, f"{nom.lower()}@exemple.com", "clau1234")
              for nom in ("Montserrat", "Joan", "Carme")]
    for senior in altres:
        try:
            view.info(f"{senior.name}: {app.groups.join_group(senior.id, lectura.id)}")
        except SeniorLifeError as error:
            view.error(f"{senior.name}: {error}")

    view.title("5. Alerta SOS")
    alert = app.alerts.trigger_sos(david.id)
    view.info(f"Alerta #{alert.id} desada a la base de dades (estat: {alert.status}).")
    for message in app.family_notifier.messages:
        view.info("NOTIFICACIÓ -> " + message)

    DatabaseConnection.reset_instance()
    view.info(f"\nDemo acabada. Dades guardades a '{DB_PATH}'.")


# ----------------------------------------------------------------------
# Menú interactiu (pantalla d'inici de la persona gran)
# ----------------------------------------------------------------------
def run_interactive():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    view = ConsoleView()
    app = App(DB_PATH)
    seed_data(app)

    view.title("SeniorLife - Inici de sessió")
    view.info("Usuari de prova: david@exemple.com / contrasenya: david123")
    try:
        user = app.users.login(view.ask("Correu:"), view.ask("Contrasenya:"))
    except SeniorLifeError as error:
        view.error(error)
        return
    if user.role != ROLE_SENIOR:
        view.info(f"Hola, {user.name}. Aquest menú és només per a persones grans.")
        return

    while True:
        view.title(f"Hola, {user.name}")
        view.info("1. Grups Socials")
        view.info("2. Emergència / SOS")
        view.info("0. Surt")
        option = view.ask("Opció:")

        if option == "1":
            keyword = view.ask("Cerca una activitat o tema (Intro = tots):")
            groups = app.groups.search_groups(keyword=keyword)
            view.show_groups(groups)
            if groups:
                choice = view.ask("Número del grup per unir-te (Intro = cap):")
                if choice.isdigit() and 1 <= int(choice) <= len(groups):
                    try:
                        view.info(app.groups.join_group(user.id, groups[int(choice) - 1].id))
                    except SeniorLifeError as error:
                        view.error(error)
        elif option == "2":
            app.alerts.trigger_sos(user.id)
            view.info("EMERGÈNCIA ENVIADA. La teva família ha estat avisada.")
            for message in app.family_notifier.messages:
                view.info("NOTIFICACIÓ -> " + message)
        elif option == "0":
            break
        else:
            view.error("Opció no vàlida.")

    DatabaseConnection.reset_instance()


if __name__ == "__main__":
    if "--interactiu" in sys.argv:
        run_interactive()
    else:
        run_demo()
