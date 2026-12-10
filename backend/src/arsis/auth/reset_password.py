"""Set a new password for an Arsis user from an interactive local command."""

import argparse
import getpass
from collections.abc import Sequence

from arsis.auth.service import reset_password
from arsis.core.database import get_session_factory


def _parse_args(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Email dell'utente")
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = _parse_args(arguments)
    password = getpass.getpass("Nuova password (minimo 12 caratteri): ")
    confirmation = getpass.getpass("Conferma password: ")
    if password != confirmation:
        raise SystemExit("Le password non coincidono")

    try:
        with get_session_factory()() as session:
            user = reset_password(session, email=options.email, password=password)
    except ValueError as exception:
        raise SystemExit(str(exception)) from exception

    print(f"Password aggiornata per {user.display_name} <{user.email}>")
    print("Se il backend segnala troppi tentativi, riavviarlo per azzerare il blocco.")


if __name__ == "__main__":
    main()
