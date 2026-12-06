"""
MODEL - Patró REPOSITORY.

Dues implementacions de cada contracte:
  * InMemory*: guarden les dades en diccionaris/llistes (per als Unit Tests).
  * SQLite*:   guarden les dades a la base de dades real (app + Integration Tests).
"""
from typing import Dict, List, Optional, Set

from model.database import DatabaseConnection
from model.entities import Alert, SocialGroup, User
from model.interfaces import IAlertRepository, ISocialGroupRepository, IUserRepository
from model.user_factory import UserFactory


# ======================================================================
#  IMPLEMENTACIONS EN MEMÒRIA
# ======================================================================
class InMemoryUserRepository(IUserRepository):
    def __init__(self):
        self._users: Dict[int, User] = {}
        self._next_id = 1

    def add(self, user: User) -> User:
        user.id = self._next_id
        self._users[user.id] = user
        self._next_id += 1
        return user

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def get_by_email(self, email: str) -> Optional[User]:
        for user in self._users.values():
            if user.email == email.strip().lower():
                return user
        return None

    def find_relatives_of(self, senior_id: int) -> List[User]:
        return [u for u in self._users.values()
                if u.role == "relative" and u.linked_senior_id == senior_id]


class InMemorySocialGroupRepository(ISocialGroupRepository):
    def __init__(self):
        self._groups: Dict[int, SocialGroup] = {}
        self._members: Dict[int, Set[int]] = {}   # id_grup -> {ids d'usuari}
        self._next_id = 1

    def add(self, group: SocialGroup) -> SocialGroup:
        group.id = self._next_id
        self._groups[group.id] = group
        self._members[group.id] = set()
        self._next_id += 1
        return group

    def get_by_id(self, group_id: int) -> Optional[SocialGroup]:
        return self._groups.get(group_id)

    def search(self, keyword: str = "", category: str = "") -> List[SocialGroup]:
        return [g for g in self._groups.values() if g.matches(keyword, category)]

    def add_member(self, group_id: int, user_id: int) -> None:
        self._members[group_id].add(user_id)

    def is_member(self, group_id: int, user_id: int) -> bool:
        return user_id in self._members.get(group_id, set())

    def count_members(self, group_id: int) -> int:
        return len(self._members.get(group_id, set()))


class InMemoryAlertRepository(IAlertRepository):
    def __init__(self):
        self._alerts: List[Alert] = []

    def add(self, alert: Alert) -> Alert:
        alert.id = len(self._alerts) + 1
        self._alerts.append(alert)
        return alert

    def get_by_id(self, alert_id: int) -> Optional[Alert]:
        for alert in self._alerts:
            if alert.id == alert_id:
                return alert
        return None

    def list_by_senior(self, senior_id: int) -> List[Alert]:
        return [a for a in self._alerts if a.senior_id == senior_id]


# ======================================================================
#  IMPLEMENTACIONS SQLITE
#  Reben la connexió Singleton (DatabaseConnection) pel constructor.
# ======================================================================
class SQLiteUserRepository(IUserRepository):
    def __init__(self, db: DatabaseConnection):
        self._conn = db.connection

    def _row_to_user(self, row) -> User:
        # Reconstruïm l'objecte del rol correcte amb la Factory
        return UserFactory.create(row["role"], row["name"], row["email"],
                                  row["password_hash"], row["linked_senior_id"], row["id"])

    def add(self, user: User) -> User:
        linked = getattr(user, "linked_senior_id", None)  # només els familiars en tenen
        cursor = self._conn.execute(
            "INSERT INTO users (name, email, password_hash, role, linked_senior_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (user.name, user.email, user.password_hash, user.role, linked))
        self._conn.commit()
        user.id = cursor.lastrowid
        return user

    def get_by_id(self, user_id: int) -> Optional[User]:
        row = self._conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._row_to_user(row) if row else None

    def get_by_email(self, email: str) -> Optional[User]:
        row = self._conn.execute("SELECT * FROM users WHERE email = ?",
                                 (email.strip().lower(),)).fetchone()
        return self._row_to_user(row) if row else None

    def find_relatives_of(self, senior_id: int) -> List[User]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE role = 'relative' AND linked_senior_id = ?",
            (senior_id,)).fetchall()
        return [self._row_to_user(r) for r in rows]


class SQLiteSocialGroupRepository(ISocialGroupRepository):
    def __init__(self, db: DatabaseConnection):
        self._conn = db.connection

    @staticmethod
    def _row_to_group(row) -> SocialGroup:
        return SocialGroup(row["name"], row["description"], row["category"],
                           row["schedule"], row["max_members"], row["id"])

    def add(self, group: SocialGroup) -> SocialGroup:
        cursor = self._conn.execute(
            "INSERT INTO social_groups (name, description, category, schedule, max_members) "
            "VALUES (?, ?, ?, ?, ?)",
            (group.name, group.description, group.category, group.schedule, group.max_members))
        self._conn.commit()
        group.id = cursor.lastrowid
        return group

    def get_by_id(self, group_id: int) -> Optional[SocialGroup]:
        row = self._conn.execute("SELECT * FROM social_groups WHERE id = ?",
                                 (group_id,)).fetchone()
        return self._row_to_group(row) if row else None

    def search(self, keyword: str = "", category: str = "") -> List[SocialGroup]:
        # Carreguem els grups i filtrem amb SocialGroup.matches() (en Python).
        # Així la cerca ignora majúscules/accents igual que la versió InMemory
        # (el LIKE de SQLite no distingeix majúscules només per a lletres ASCII).
        rows = self._conn.execute("SELECT * FROM social_groups ORDER BY id").fetchall()
        groups = [self._row_to_group(r) for r in rows]
        return [g for g in groups if g.matches(keyword, category)]

    def add_member(self, group_id: int, user_id: int) -> None:
        self._conn.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)",
                           (group_id, user_id))
        self._conn.commit()

    def is_member(self, group_id: int, user_id: int) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM group_members WHERE group_id = ? AND user_id = ?",
            (group_id, user_id)).fetchone()
        return row is not None

    def count_members(self, group_id: int) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS total FROM group_members WHERE group_id = ?",
            (group_id,)).fetchone()
        return row["total"]


class SQLiteAlertRepository(IAlertRepository):
    def __init__(self, db: DatabaseConnection):
        self._conn = db.connection

    @staticmethod
    def _row_to_alert(row) -> Alert:
        return Alert(row["senior_id"], row["created_at"], row["status"], row["id"])

    def add(self, alert: Alert) -> Alert:
        cursor = self._conn.execute(
            "INSERT INTO alerts (senior_id, created_at, status) VALUES (?, ?, ?)",
            (alert.senior_id, alert.created_at, alert.status))
        self._conn.commit()
        alert.id = cursor.lastrowid
        return alert

    def get_by_id(self, alert_id: int) -> Optional[Alert]:
        row = self._conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return self._row_to_alert(row) if row else None

    def list_by_senior(self, senior_id: int) -> List[Alert]:
        rows = self._conn.execute("SELECT * FROM alerts WHERE senior_id = ? ORDER BY id",
                                  (senior_id,)).fetchall()
        return [self._row_to_alert(r) for r in rows]
