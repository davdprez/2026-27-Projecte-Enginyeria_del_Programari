"""
CONTROLLER - Lògica d'aplicació.

Els controladors reben els repositoris pel constructor (injecció de dependències)
i només coneixen les interfícies (IUserRepository, ...), mai SQLite directament.
"""
from datetime import datetime
from typing import Dict, List, Optional

from model.entities import (
    MIN_PASSWORD_LENGTH, ROLE_RELATIVE, ROLE_SENIOR,
    Alert, SeniorLifeError, SocialGroup, User, hash_password,
)
from model.interfaces import (
    IAlertObserver, IAlertRepository, ISocialGroupRepository, IUserRepository,
)
from model.user_factory import UserFactory


# ----------------------------------------------------------------------
# Gestió d'usuaris
# ----------------------------------------------------------------------
class UserController:
    def __init__(self, user_repo: IUserRepository):
        self.user_repo = user_repo

    def register(self, role: str, name: str, email: str, password: str,
                 linked_senior_id: Optional[int] = None) -> User:
        """Registra un usuari nou del rol indicat."""
        if len(password) < MIN_PASSWORD_LENGTH:
            raise SeniorLifeError(
                f"La contrasenya ha de tenir almenys {MIN_PASSWORD_LENGTH} caràcters.")
        if self.user_repo.get_by_email(email):
            raise SeniorLifeError("Ja existeix un usuari amb aquest correu.")

        # Un familiar només es pot vincular a una persona gran que existeixi
        if role == ROLE_RELATIVE and linked_senior_id is not None:
            senior = self.user_repo.get_by_id(linked_senior_id)
            if senior is None or senior.role != ROLE_SENIOR:
                raise SeniorLifeError("La persona gran indicada no existeix.")

        # La Factory valida el rol i crea la subclasse correcta
        user = UserFactory.create(role, name, email, hash_password(password), linked_senior_id)
        return self.user_repo.add(user)

    def login(self, email: str, password: str) -> User:
        """Inicia sessió: retorna l'usuari o llança un error genèric."""
        user = self.user_repo.get_by_email(email)
        if user is None or user.password_hash != hash_password(password):
            raise SeniorLifeError("Correu o contrasenya incorrectes.")
        return user


# ----------------------------------------------------------------------
# CU03 - Unir-se a un grup social
# ----------------------------------------------------------------------
class SocialGroupController:
    def __init__(self, group_repo: ISocialGroupRepository, user_repo: IUserRepository):
        self.group_repo = group_repo
        self.user_repo = user_repo

    def create_group(self, name: str, description: str, category: str,
                     schedule: str, max_members: int) -> SocialGroup:
        if not name.strip():
            raise SeniorLifeError("El nom del grup és obligatori.")
        if max_members < 1:
            raise SeniorLifeError("El grup ha de tenir almenys 1 plaça.")
        group = SocialGroup(name.strip(), description, category, schedule, max_members)
        return self.group_repo.add(group)

    def search_groups(self, keyword: str = "", category: str = "") -> List[SocialGroup]:
        """Cerca per paraula clau i/o categoria. Si no hi ha coincidències retorna []."""
        return self.group_repo.search(keyword, category)

    def search_with_status(self, user_id: int, keyword: str = "", category: str = "") -> List[dict]:
        """Com search_groups, però cada grup inclou places ocupades i si l'usuari ja hi és.
        És el que necessita la vista web per pintar el botó 'Uneix-te al grup'."""
        result = []
        for group in self.search_groups(keyword, category):
            members = self.group_repo.count_members(group.id)
            result.append({
                "id": group.id, "name": group.name, "description": group.description,
                "category": group.category, "schedule": group.schedule,
                "max_members": group.max_members, "members": members,
                "joined": self.group_repo.is_member(group.id, user_id),
                "full": members >= group.max_members,
            })
        return result

    def join_group(self, user_id: int, group_id: int) -> str:
        """Inscriu una persona gran a un grup. Retorna el missatge de confirmació
        o llança SeniorLifeError amb el motiu pel qual no s'ha pogut fer."""
        user = self.user_repo.get_by_id(user_id)
        if user is None:
            raise SeniorLifeError("L'usuari no existeix.")
        if user.role != ROLE_SENIOR:                                  # validació 1: rol
            raise SeniorLifeError("Només les persones grans es poden unir a un grup social.")

        group = self.group_repo.get_by_id(group_id)
        if group is None:
            raise SeniorLifeError("El grup no existeix.")
        if self.group_repo.is_member(group_id, user_id):              # validació 2: duplicat
            raise SeniorLifeError("Ja estàs inscrit en aquest grup.")
        if self.group_repo.count_members(group_id) >= group.max_members:  # validació 3: places
            raise SeniorLifeError("El grup està ple: no queden places disponibles.")

        self.group_repo.add_member(group_id, user_id)
        return (f"T'has unit al grup correctament. Ja formes part del grup "
                f"«{group.name}». Recorda consultar l'horari: {group.schedule}.")


# ----------------------------------------------------------------------
# Alerta SOS  (patró OBSERVER: AlertController és el "subjecte")
# ----------------------------------------------------------------------
class AlertController:
    def __init__(self, alert_repo: IAlertRepository, user_repo: IUserRepository):
        self.alert_repo = alert_repo
        self.user_repo = user_repo
        self._observers: List[IAlertObserver] = []

    def subscribe(self, observer: IAlertObserver) -> None:
        """Registra un observador perquè rebi els avisos SOS."""
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: IAlertObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def trigger_sos(self, senior_id: int) -> Alert:
        """Una persona gran activa l'SOS: es desa l'alerta i s'avisa tots els observadors."""
        senior = self.user_repo.get_by_id(senior_id)
        if senior is None or senior.role != ROLE_SENIOR:
            raise SeniorLifeError("Només una persona gran pot activar l'alerta SOS.")

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        alert = self.alert_repo.add(Alert(senior_id=senior_id, created_at=now))

        for observer in self._observers:   # notificació automàtica
            observer.notify(alert, senior)
        return alert


class FamilyNotifier(IAlertObserver):
    """Observador concret: avisa els familiars vinculats a la persona gran.
    En un sistema real enviaria un SMS o una notificació push; aquí desa els
    missatges en una llista (self.messages) perquè sigui fàcil de comprovar."""

    def __init__(self, user_repo: IUserRepository):
        self.user_repo = user_repo
        self.messages: List[str] = []          # tots els missatges enviats
        self._inbox: Dict[int, List[str]] = {}  # bústia de cada familiar (id -> missatges)

    def notify(self, alert: Alert, senior: User) -> None:
        for relative in self.user_repo.find_relatives_of(senior.id):
            text = (f"AVÍS SOS per a {relative.name}: {senior.name} ha activat "
                    f"l'emergència el {alert.created_at}.")
            self.messages.append(text)
            self._inbox.setdefault(relative.id, []).append(text)

    def messages_for(self, relative_id: int) -> List[str]:
        """Missatges rebuts per un familiar concret (la web els mostra al seu panell)."""
        return list(self._inbox.get(relative_id, []))
