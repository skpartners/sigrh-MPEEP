"""Exigences d'un mot de passe, et repérage de ceux qu'il faut changer."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

LONGUEUR_MIN = 10
REGLE = (
    f"Au moins {LONGUEUR_MIN} caractères, avec une majuscule, une minuscule et un chiffre, "
    "sans votre matricule ni un mot de passe courant ou proche de votre nom."
)


class MotDePasseRobuste:
    """Validateur Django, déclaré dans AUTH_PASSWORD_VALIDATORS."""

    def validate(self, password, user=None):
        complet = (
            len(password) >= LONGUEUR_MIN
            and any(c.isupper() for c in password)
            and any(c.islower() for c in password)
            and any(c.isdigit() for c in password)
        )
        matricule = (getattr(user, "username", "") or "").lower()
        if not complet or (matricule and matricule in password.lower()):
            raise ValidationError(REGLE, code="mot_de_passe_faible")

    def get_help_text(self):
        return REGLE


def refus(mot_de_passe: str, user=None) -> str:
    """Message expliquant pourquoi le mot de passe est refusé ; vide s'il convient."""
    try:
        validate_password(mot_de_passe, user)
    except ValidationError as exc:
        return " ".join(dict.fromkeys(exc.messages))
    return ""
