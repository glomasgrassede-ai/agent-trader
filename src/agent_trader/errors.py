"""Erreurs présentées à l'utilisateur, avec leur code de sortie."""


class LabError(Exception):
    exit_code = 5


class UsageError(LabError):
    exit_code = 2


class DataError(LabError):
    exit_code = 3


class RefusedError(LabError):
    """Une règle du labo interdit l'action ; la contourner n'est pas une solution."""

    exit_code = 4
