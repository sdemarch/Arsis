"""Catalogues every new association starts with.

Same content the SQLite changesets 0002-0021 seeded. In PostgreSQL catalogues belong
to each association, so provisioning creates them instead of the migrations.
"""

from typing import Any, Final

REFUND_RULES: Final[dict[str, Any]] = {
    "amounts": {"rehearsal": "0.00", "concert": "0.00", "event": "0.00"},
    "mileage": {
        "enabled_types": ["event"],
        "rate_per_km": "0.00",
        "passenger_bonus_pct": 0,
        "max_bonus_passengers": 4,
    },
}


def app_settings(association_name: str) -> tuple[tuple[str, Any, str], ...]:
    """(key, value, description); values are stored as JSON."""
    return (
        ("archive.google_drive_url", "", "URL della cartella principale Google Drive"),
        ("ui.default_theme", "light", "Tema predefinito dell’interfaccia"),
        (
            "organization.name",
            association_name,
            "Denominazione visualizzata dell’organizzazione",
        ),
        (
            "activities.refund_rules",
            REFUND_RULES,
            "Importo del rimborso per presenza registrata, per tipologia di attività, "
            "e rimborso chilometrico",
        ),
    )


# (code, name, plural_name, description)
ROLE_TYPES: Final = (
    ("member", "Socio", "Soci", "Iscritto all'associazione, con tessera e quota."),
    ("musician", "Musicante", "Musicanti", "Suona nella banda, con strumenti e sezione."),
    ("student", "Allievo", "Allievi", "Iscritto ai corsi della scuola."),
    ("teacher", "Insegnante", "Insegnanti", "Tiene corsi e lezioni della scuola."),
)

# (code, name, plural_name, color)
ACTIVITY_TYPES: Final = (
    ("rehearsal", "Prova", "Prove", "#1D9E75"),
    ("concert", "Concerto", "Concerti", "#378ADD"),
    ("event", "Processione", "Processioni", "#BA7517"),
)

# (name, description)
ACTIVITY_ROLES: Final = (
    ("Maestro", "Dirige la banda nell'attività."),
    ("Capobanda", "Guida la banda durante la sfilata."),
    ("Presentatore", "Presenta il programma al pubblico."),
)

SECTIONS: Final = (
    "Clarinetti",
    "Trombe",
    "Corni",
    "Oboi",
    "Flauti",
    "Ottoni",
    "Percussioni",
    "Sax",
)

# (name, section)
INSTRUMENTS: Final = (
    ("Clarinetto", "Clarinetti"),
    ("Clarinetto Basso", "Clarinetti"),
    ("Clarinetto Piccolo", "Clarinetti"),
    ("Cornetta", "Trombe"),
    ("Corno", "Corni"),
    ("Corno Inglese", "Oboi"),
    ("Flauto Traverso", "Flauti"),
    ("Flicorno Baritono", "Ottoni"),
    ("Flicorno Contralto", "Corni"),
    ("Flicorno Soprano", "Ottoni"),
    ("Flicorno Tenore", "Ottoni"),
    ("Glockenspiel", "Percussioni"),
    ("Grancassa", "Percussioni"),
    ("Marimba", "Percussioni"),
    ("Oboe", "Oboi"),
    ("Ottavino", "Flauti"),
    ("Piatti", "Percussioni"),
    ("Rullante", "Percussioni"),
    ("Sax Baritono", "Sax"),
    ("Sax Contralto", "Sax"),
    ("Sax Soprano", "Sax"),
    ("Sax Tenore", "Sax"),
    ("Timpani", "Percussioni"),
    ("Tromba", "Ottoni"),
    ("Trombone", "Ottoni"),
    ("Tuba", "Ottoni"),
    ("Vibrafono", "Percussioni"),
    ("Xilofono", "Percussioni"),
)

# (name, direction, required_person_role, course_required, color)
ACCOUNTING_CATEGORIES: Final = (
    ("Retta scuola", "income", "student", True, "#1D9E75"),
    ("Quota associativa", "income", "member", False, "#378ADD"),
    ("Contributo o donazione", "income", None, False, "#2BA8A0"),
    ("Incasso evento", "income", None, False, "#7F77DD"),
    ("Rimborso insegnante", "expense", "teacher", True, "#D85A30"),
    ("Acquisto materiali", "expense", None, False, "#BA7517"),
    ("Spesa attività", "expense", None, False, "#C2507A"),
    ("Commissione bancaria", "expense", None, False, "#5A6572"),
    ("Altro", "both", None, False, None),
)
