"""
MODEL - Contractes (interfícies) amb abc.ABC.

Els controladors només coneixen aquestes interfícies, no les implementacions
concretes. Així podem canviar InMemory per SQLite sense tocar la lògica.
"""
from abc import ABC, abstractmethod
from typing import List, Optional

from model.entities import Alert, SocialGroup, User


class IUserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> User:
        """Desa l'usuari, li assigna un id i el retorna."""

    @abstractmethod
    def get_by_id(self, user_id: int) -> Optional[User]:
        """Retorna l'usuari o None si no existeix."""

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[User]:
        """Retorna l'usuari amb aquest correu o None."""

    @abstractmethod
    def find_relatives_of(self, senior_id: int) -> List[User]:
        """Retorna els familiars vinculats a una persona gran."""


class ISocialGroupRepository(ABC):
    @abstractmethod
    def add(self, group: SocialGroup) -> SocialGroup:
        """Desa el grup, li assigna un id i el retorna."""

    @abstractmethod
    def get_by_id(self, group_id: int) -> Optional[SocialGroup]:
        """Retorna el grup o None."""

    @abstractmethod
    def search(self, keyword: str = "", category: str = "") -> List[SocialGroup]:
        """Retorna els grups que coincideixen (llista buida si no n'hi ha cap)."""

    @abstractmethod
    def add_member(self, group_id: int, user_id: int) -> None:
        """Inscriu un usuari al grup."""

    @abstractmethod
    def is_member(self, group_id: int, user_id: int) -> bool:
        """Indica si l'usuari ja és al grup."""

    @abstractmethod
    def count_members(self, group_id: int) -> int:
        """Nombre de membres actuals del grup."""


class IAlertRepository(ABC):
    @abstractmethod
    def add(self, alert: Alert) -> Alert:
        """Desa l'alerta, li assigna un id i la retorna."""

    @abstractmethod
    def get_by_id(self, alert_id: int) -> Optional[Alert]:
        """Retorna l'alerta o None."""

    @abstractmethod
    def list_by_senior(self, senior_id: int) -> List[Alert]:
        """Retorna totes les alertes d'una persona gran."""


class IAlertObserver(ABC):
    """Qualsevol classe que vulgui rebre avisos SOS ha d'implementar aquest contracte."""

    @abstractmethod
    def notify(self, alert: Alert, senior: User) -> None:
        """Es crida automàticament quan una persona gran activa l'SOS."""
