"""
MODEL - Entitats del domini de SeniorLife.

Aquí hi ha les classes de dades (dataclasses), les constants de rols
i l'excepció pròpia de l'aplicació. No depèn de cap altra capa.
"""
import hashlib
from dataclasses import dataclass
from typing import Optional

# --- Rols d'usuari (coincideixen amb la pantalla "Selecciona el teu rol") ---
ROLE_SENIOR = "senior"      # Persona gran
ROLE_RELATIVE = "relative"  # Familiar
ROLE_DOCTOR = "doctor"      # Personal mèdic
ROLE_FINANCE = "finance"    # Finances

# --- Categories d'activitat (botons de la pantalla "Grups Socials") ---
CATEGORIES = ["Passejades", "Lectura", "Jocs de taula", "Manualitats"]

MIN_PASSWORD_LENGTH = 6


class SeniorLifeError(Exception):
    """Error de l'aplicació. El missatge sempre està en català i es pot mostrar a l'usuari."""


def hash_password(password: str) -> str:
    """Retorna el hash SHA-256 de la contrasenya (mai guardem la contrasenya en clar).
    Nota: en un projecte real s'utilitzaria una sal (p. ex. hashlib.pbkdf2_hmac)."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------
# Usuaris: una classe base i una subclasse per rol
# ----------------------------------------------------------------------
@dataclass
class User:
    name: str
    email: str
    password_hash: str
    id: Optional[int] = None   # l'assigna el repositori en desar
    role = "user"              # atribut de classe (sense anotació => no és un camp)


@dataclass
class Senior(User):
    role = ROLE_SENIOR


@dataclass
class Relative(User):
    role = ROLE_RELATIVE
    linked_senior_id: Optional[int] = None  # persona gran a la qual està vinculat


@dataclass
class Doctor(User):
    role = ROLE_DOCTOR


@dataclass
class Finance(User):
    role = ROLE_FINANCE


# ----------------------------------------------------------------------
# Grups socials
# ----------------------------------------------------------------------
@dataclass
class SocialGroup:
    name: str
    description: str
    category: str
    schedule: str
    max_members: int
    id: Optional[int] = None

    def matches(self, keyword: str = "", category: str = "") -> bool:
        """Indica si el grup coincideix amb la cerca (paraula clau i/o categoria).
        Es fa servir tant al repositori InMemory com al SQLite, així es comporten igual."""
        keyword = keyword.strip().lower()
        category = category.strip().lower()
        if category and self.category.lower() != category:
            return False
        if keyword:
            text = f"{self.name} {self.description} {self.category}".lower()
            if keyword not in text:
                return False
        return True


# ----------------------------------------------------------------------
# Alertes SOS
# ----------------------------------------------------------------------
@dataclass
class Alert:
    senior_id: int
    created_at: str            # format "AAAA-MM-DD HH:MM:SS"
    status: str = "activa"
    id: Optional[int] = None
