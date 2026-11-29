"""Utente della richiesta corrente (contextvar): impostato dal livello di autenticazione dell'API,
letto dal livello dati. Fuori da una richiesta autenticata vale 'local' (uso locale/test)."""
from __future__ import annotations

from contextvars import ContextVar

LOCAL_USER = "local"
_user: ContextVar[str] = ContextVar("astro_user", default=LOCAL_USER)


def current_user() -> str:
    return _user.get()


def set_user(uid: str):
    return _user.set(uid)


def reset_user(token):
    _user.reset(token)
