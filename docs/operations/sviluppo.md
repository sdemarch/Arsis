# Sviluppo locale

## Prerequisiti

- Python 3.14 (`py -3.14`);
- Node.js 24;
- PostgreSQL 18 locale (stessa major di Neon), ad esempio in Docker:

  ```powershell
  docker run -d --name arsis-pg -e POSTGRES_PASSWORD=... -p 5432:5432 postgres:18
  ```

- Liquibase 5 e Java 17+ (`ARSIS_JAVA_HOME` o `JAVA_HOME`) per applicare il
  changelog e rigenerare il codice.

Configurazione in file non versionati, modello in `.env.example`: `.env` per le
impostazioni comuni, `.env.local` (profilo predefinito) per le connessioni al
PostgreSQL locale. Per lavorare sul branch Neon `dev`:
`$env:ARSIS_ENV_FILE = ".env.neon-dev"`.

```powershell
cd backend
py -3.14 -m pip install -e ".[dev]"
cd ..\frontend
npm install
cd ..
```

Dopo ogni modifica di `pyproject.toml` reinstallare il backend: un `.venv` vecchio
può non avere tutte le dipendenze.

## Database

```powershell
# una volta per server: ruoli arsis_owner/app/platform, database arsis e arsis_test
$env:PG_ADMIN_URL = "postgresql://postgres:...@localhost:5432/postgres"
py -3.14 .\scripts\pg_bootstrap.py

# changelog su entrambi i database
py -3.14 .\scripts\liquibase_pg.py update
py -3.14 .\scripts\liquibase_pg.py update --url-var TEST_MIGRATION_DATABASE_URL

# associazione ASSOCIATION_SLUG e cataloghi predefiniti (idempotente)
arsis-provision
```

`arsis-provision` (`--slug`, `--name` per un'associazione diversa) si collega come
`arsis_platform` (`PLATFORM_DATABASE_URL`) e crea l'associazione con impostazioni,
tipi di ruolo, tipologie di attività, sezioni, strumenti, ruoli delle attività e
categorie contabili. L'API lavora sempre nell'associazione di `ASSOCIATION_SLUG`:
se non esiste non vede alcun dato.

Il primo responsabile si crea dalla pagina di accesso, oppure con

```powershell
cd backend
py -3.14 -m arsis.auth.bootstrap --email "responsabile@example.it" --display-name "Responsabile"
```

che chiede la password, funziona solo con `users` vuota e crea anche il membership
`admin` nell'associazione configurata (`ASSOCIATION_NOT_PROVISIONED` se
`arsis-provision` non è stato eseguito). Non c'è ancora un seed dimostrativo: quello
a due associazioni è previsto al passo 5 del
[piano database](../PIANO_DB_MULTITENANT.md#ordine-di-lavoro).

### Aggiungere un changeset

1. Creare `database/changelog-pg/changes/NNNN-descrizione.sql` (formatted SQL,
   `--changeset arsis:NNNN-...`) e aggiungerlo a `db.changelog-master.yaml`.
2. Applicarlo con `py -3.14 .\scripts\liquibase_pg.py update` (e su `arsis_test`).
3. Rigenerare modelli e DTO con `py -3.14 .\scripts\generate_backend_schema.py` e
   versionarli insieme al changeset.
4. Se cambiano i cataloghi predefiniti, aggiornare
   `backend/src/arsis/associations/defaults.py`.

Dettagli in [database/README.md](../../database/README.md).

## Avvio

In due terminali:

```powershell
cd backend; py -3.14 -m uvicorn arsis.main:app --reload --port 8000
cd frontend; npm start
```

Il server di sviluppo Angular inoltra `/api` e `/health` al backend
(`proxy.conf.json`). Controlli: `http://localhost:8000/health/live`,
`/health/ready`, documentazione API su `/docs`.

Gli orari di attività e lezioni viaggiano nell'API come ora locale senza offset
(`2026-05-10T20:45`) nel fuso `APP_TIMEZONE` (predefinito `Europe/Rome`); nel
database sono `timestamptz`.

## Controlli prima di una PR

Gli stessi della CI:

```powershell
cd backend
py -3.14 -m ruff check src tests
py -3.14 -m mypy
py -3.14 -m pytest -q
cd ..
py -3.14 .\scripts\generate_backend_schema.py --check
cd frontend
npm run build
```

I test usano il database `arsis_test` (`TEST_DATABASE_URL`, come `arsis_app`, così
RLS è attiva; `TEST_MIGRATION_DATABASE_URL` come `arsis_owner`). La fixture
`database` svuota le tabelle e crea l'associazione senza cataloghi predefiniti.
Il changelog va applicato a `arsis_test` prima dei test.

## Stile

- Colori, font, spaziature, raggi, ombre e transizioni stanno solo in
  `frontend/src/styles/tokens.css` ([design tokens](../riferimenti/design-tokens.md)).
- Ruff `check` è obbligatorio; `format` non è ancora applicato a tutto il codice
  (vedi [TODO](../TODO.md)): formattare solo i file nuovi.
- Messaggi di commit in stile Conventional Commits (`feat(area): …`).
