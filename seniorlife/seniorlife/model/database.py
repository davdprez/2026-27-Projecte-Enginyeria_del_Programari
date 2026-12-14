"""
MODEL - Patró SINGLETON.

DatabaseConnection garanteix que a tota l'aplicació només hi ha UNA connexió
a SQLite. Per als tests es pot passar ":memory:" (base de dades temporal).
"""
import sqlite3


class DatabaseConnection:
    _instance = None  # l'única instància de la classe

    def __init__(self, db_path: str):
        # Evitem crear instàncies "a mà": cal passar per get_instance()
        if DatabaseConnection._instance is not None:
            raise RuntimeError("Fes servir DatabaseConnection.get_instance().")
        self.db_path = db_path
        self.connection = sqlite3.connect(db_path)
        self.connection.row_factory = sqlite3.Row   # permet row["nom_columna"]
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._create_tables()

    @classmethod
    def get_instance(cls, db_path: str = "seniorlife.db") -> "DatabaseConnection":
        """Retorna la instància única; la crea la primera vegada.
        Si ja existeix, s'ignora db_path (és el comportament típic d'un Singleton)."""
        if cls._instance is None:
            cls._instance = cls(db_path)
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """Tanca la connexió i oblida la instància. Imprescindible als tests,
        perquè cada test comenci amb una base de dades buida."""
        if cls._instance is not None:
            cls._instance.connection.close()
            cls._instance = None

    def _create_tables(self) -> None:
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                linked_senior_id INTEGER REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS social_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                schedule TEXT NOT NULL,
                max_members INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS group_members (
                group_id INTEGER NOT NULL REFERENCES social_groups(id),
                user_id INTEGER NOT NULL REFERENCES users(id),
                PRIMARY KEY (group_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                senior_id INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL,
                status TEXT NOT NULL
            );
        """)
        self.connection.commit()
