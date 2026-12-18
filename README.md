# Arsis

Monorepo del gestionale Arsis per associazioni musicali, in evoluzione verso una
**webapp multi-tenant**: frontend Angular, API FastAPI e database PostgreSQL gestito
da Neon, con schema versionato tramite Liquibase.

## Infrastruttura

| Componente | Tecnologia | Hosting |
|---|---|---|
| Frontend | SPA Angular standalone | Vercel (proxy `/api/*` verso il backend) |
| API | FastAPI modulare sotto `/api/v1` | Railway |
| Database | PostgreSQL 18, schema condiviso multi-tenant con RLS | Neon (`production`, `dev`) |
| Migrazioni | Liquibase 5, changelog `database/changelog-pg/` | eseguite come fase separata del rilascio |

Ogni dato di dominio porta `association_id`; l'isolamento tra associazioni è
garantito da chiavi esterne composte e da row-level security PostgreSQL, oltre che
dallo scope applicativo. L'app si collega con ruoli distinti:

- `arsis_app`: API, solo DML e soggetto a RLS (su Neon tramite host `-pooler`);
- `arsis_platform`: provisioning e operazioni di super-admin;
- `arsis_owner`: proprietario dello schema, usato solo da Liquibase e dalla
  generazione dei modelli (connessione diretta).

Dettagli in [Piano web SaaS](docs/PIANO_WEB_SAAS.md) e
[Piano database multi-tenant](docs/PIANO_DB_MULTITENANT.md).

### Stato della transizione

- ✅ Il backend gira solo su PostgreSQL: SQLite, runtime locale, installer Windows,
  aggiornamenti dall'app ed export `.arsis-save` sono stati rimossi.
- ✅ Changelog 0001–0003 applicato su PostgreSQL locale (`arsis`, `arsis_test`) e
  sui branch Neon `dev` e `production`; modelli e DTO generati da PostgreSQL.
- ✅ Contesto tenant per transazione: ogni richiesta lavora per ora in **una sola
  associazione**, scelta da `ASSOCIATION_SLUG`.
- ⏭ Prossimo passo: seed a due associazioni e contatori per associazione (passo 5
  del [piano database](docs/PIANO_DB_MULTITENANT.md#ordine-di-lavoro)).

## Struttura

- `frontend/`: SPA Angular standalone, suddivisa per aree funzionali.
- `backend/`: API FastAPI modulare sotto `/api/v1`.
- `database/`: changelog Liquibase PostgreSQL (`changelog-pg/`) e dipendenze del
  driver JDBC.
- `docs/`: stato, TODO, specifica, architettura, piani e procedure operative
  ([indice](docs/README.md)).
- `scripts/`: comandi di supporto a sviluppo, bootstrap e migrazioni.
- `neon.ts`, `package.json`: configurazione del progetto Neon per la CLI
  (`neon checkout`; i nuovi branch scadono dopo 7 giorni).

## Configurazione e ambienti

Le impostazioni si leggono da file non versionati, con modello in `.env.example`:

| File | Contenuto |
|---|---|
| `.env` | impostazioni comuni dell'app e variabili scritte da `neon checkout` |
| `.env.local` | profilo predefinito: PostgreSQL locale |
| `.env.neon-dev` | profilo per il branch Neon `dev` |

Il profilo viene caricato dopo `.env` e lo sovrascrive. Per usare Neon `dev` nella
sessione corrente:

```powershell
$env:ARSIS_ENV_FILE = ".env.neon-dev"
```

Variabili principali: `DATABASE_URL`, `PLATFORM_DATABASE_URL`,
`MIGRATION_DATABASE_URL`, `TEST_DATABASE_URL`, `TEST_MIGRATION_DATABASE_URL`,
`ASSOCIATION_SLUG` (predefinito `associazione`), `ASSOCIATION_NAME`,
`APP_TIMEZONE` (predefinito `Europe/Rome`). Su Neon usare sempre
`sslmode=require` e `channel_binding=require`. Le password restano in `.env*` locali
e nei segreti di Railway/CI, mai nel repository.

## Database PostgreSQL

Prerequisiti: PostgreSQL 18 in locale, ad esempio in Docker (stessa major di
Neon), Python 3.14, Liquibase 5 e Java 17 o superiore.

```powershell
# una volta per server: ruoli arsis_owner/app/platform e database arsis, arsis_test
$env:PG_ADMIN_URL = "postgresql://postgres:...@localhost:5432/postgres"
py -3.14 .\scripts\pg_bootstrap.py

# driver JDBC e migrazioni
.\database\.lpm\lpm.exe install
$env:ARSIS_JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-21..."
py -3.14 .\scripts\liquibase_pg.py update
py -3.14 .\scripts\liquibase_pg.py update --url-var TEST_MIGRATION_DATABASE_URL

# associazione ASSOCIATION_SLUG e cataloghi predefiniti, come arsis_platform
# (idempotente; richiede il backend installato, vedi sotto)
arsis-provision
```

`liquibase_pg.py` passa URL e credenziali del profilo selezionato a Liquibase tramite
variabili d'ambiente. Lo schema si modifica solo con nuovi changeset additivi in
`database/changelog-pg/`, mai con DDL manuale da console Neon. Prima di eseguire il
bootstrap su Neon verificare che `.env` punti al branch giusto (`NEON_BRANCH`).
Altri dettagli in [database/README.md](database/README.md).

## Avvio in sviluppo

Prerequisiti: Python 3.14, Node.js 24, PostgreSQL 18 locale preparato come sopra.

1. Creare `.env` e `.env.local` dal modello `.env.example`.
2. Installare le dipendenze backend e frontend:

   ```powershell
   Set-Location backend
   py -3.14 -m pip install -e ".[dev]"
   Set-Location ..\frontend
   npm install
   ```

3. Avviare backend e frontend in due terminali:

   ```powershell
   cd backend; py -3.14 -m uvicorn arsis.main:app --reload --port 8000
   cd frontend; npm start
   ```

4. Al primo accesso la pagina di login chiede di creare il primo responsabile
   (richiede che `arsis-provision` sia già stato eseguito).

Dettagli in [Sviluppo locale](docs/operations/sviluppo.md).

Endpoint di controllo (usati anche da Railway): `http://localhost:8000/health/live`
e `http://localhost:8000/health/ready`.

Il frontend chiama sempre `/api/v1` sul proprio origin: in sviluppo tramite
`frontend/proxy.conf.json`, in produzione tramite il proxy Vercel.

## Stile dell'interfaccia

Colori, font, spaziature, raggi, ombre e transizioni si modificano in un solo punto:

`frontend/src/styles/tokens.css`

I componenti non contengono colori di brand hardcoded. La palette dei corsi è invece
un dato applicativo e si trova in `frontend/src/app/core/config/course-colors.ts`.

## Controlli

Ogni pull request esegue `.github/workflows/ci.yml` su un servizio `postgres:18`:
ruoli e database con `pg_bootstrap.py`, changelog applicato da zero con l'immagine
Docker del backend, Ruff, mypy, pytest, confronto dei modelli generati e build
Angular. Restano da aggiungere i test di isolamento tra associazioni.

## Deploy

Railway (API) e Vercel (frontend), con un ambiente di staging dal branch `dev` e la
produzione da `master`; a ogni deploy Railway applica il changelog e il provisioning
prima di avviare la nuova versione. Procedura in [Rilascio](docs/operations/rilascio.md);
backup e ripristino sono affidati a Neon ([Backup](docs/operations/salvataggi.md)).

## Documenti di riferimento

- [Indice della documentazione](docs/README.md)
- [Stato](docs/STATO.md) e [TODO](docs/TODO.md)
- [Specifica funzionale](docs/SPECIFICA_FUNZIONALE.md)
- [Architettura](docs/ARCHITETTURA.md)
- [Piano web SaaS](docs/PIANO_WEB_SAAS.md)
- [Piano database multi-tenant](docs/PIANO_DB_MULTITENANT.md)
- [Sviluppo locale](docs/operations/sviluppo.md) e [Rilascio](docs/operations/rilascio.md)
- [Design tokens v1.1](docs/riferimenti/design-tokens.md)
