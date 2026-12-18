"""
MODEL - Patró FACTORY METHOD.

UserFactory centralitza la creació dels usuaris segons el rol. Qui el fa servir
no necessita saber quina subclasse concreta s'instancia.
"""
from typing import Optional

from model.entities import (
    ROLE_DOCTOR, ROLE_FINANCE, ROLE_RELATIVE, ROLE_SENIOR,
    Doctor, Finance, Relative, Senior, SeniorLifeError, User,
)


class UserFactory:
    # Taula rol -> classe. Per afegir un rol nou només cal afegir-hi una línia.
    _ROLES = {
        ROLE_SENIOR: Senior,
        ROLE_RELATIVE: Relative,
        ROLE_DOCTOR: Doctor,
        ROLE_FINANCE: Finance,
    }

    @staticmethod
    def create(role: str, name: str, email: str, password_hash: str,
               linked_senior_id: Optional[int] = None,
               user_id: Optional[int] = None) -> User:
        """Crea l'usuari del rol indicat o llança SeniorLifeError si el rol no és vàlid."""
        if role not in UserFactory._ROLES:
            raise SeniorLifeError(f"Rol no vàlid: '{role}'.")
        if not name or not name.strip():
            raise SeniorLifeError("El nom és obligatori.")
        if not email or not email.strip():
            raise SeniorLifeError("El correu és obligatori.")

        name = name.strip()
        email = email.strip().lower()

        if role == ROLE_RELATIVE:
            return Relative(name, email, password_hash, user_id, linked_senior_id)
        user_class = UserFactory._ROLES[role]
        return user_class(name, email, password_hash, user_id)
