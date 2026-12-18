# Arsis — Architettura

_Aggiornato: 18 dicembre 2026_

Come è costruita Arsis e perché. I requisiti di prodotto sono in
[Specifica funzionale](SPECIFICA_FUNZIONALE.md); cosa è già implementato è in
[Stato](STATO.md).

Questo documento sostituisce la specifica tecnica v0.3 e gli ADR 0001–0004:
le loro decisioni ancora valide sono riportate nella sezione 2.

## 1. Panoramica

Arsis è una **webapp multi-tenant a monolite modulare**: la SPA Angular è servita
da Vercel, che inoltra `/api` e `/health` all'API FastAPI su Railway; i dati stanno
in PostgreSQL su Neon, in uno schema condiviso fra le associazioni.

```mermaid
flowchart LR
    U[Responsabile] -->|HTTPS| V[Vercel: Angular + middleware]
    V -->|/api, /health| API[FastAPI /api/v1 su Railway]
    API --> SVC[Servizi di dominio]
    SVC --> REPO[Repository SQLAlchemy]
    REPO -->|arsis_app, pooler| DB[(Neon PostgreSQL, RLS)]
    REL[release.sh: Liquibase + arsis-provision] -->|arsis_owner, arsis_platform| DB
```

- Angular gestisce presentazione, navigazione e validazioni immediate.
- FastAPI applica autenticazione, validazioni definitive e regole di business.
- PostgreSQL garantisce persistenza, vincoli, transazioni e isolamento fra
  associazioni (FK composte e row-level security).
- L'API è l'unico canale fra frontend e dati.

Non sono previsti microservizi, code né real-time. Dettagli e avanzamento della
parte multi-tenant in [Piano database multi-tenant](PIANO_DB_MULTITENANT.md).

## 2. Decisioni

| Tema | Decisione | Origine |
|---|---|---|
| Stack | Python 3.14, FastAPI 0.140, SQLAlchemy 2.0 sincrono (`<2.1`), Pydantic 2; Angular 22 standalone, TypeScript strict, Node.js 24 | ADR 0001 |
| Database | PostgreSQL su Neon, schema unico condiviso con `association_id`, FK composte e RLS (supera ADR 0002, che sceglieva SQLite) | 8 |
| Distribuzione | Webapp: API su Railway, Angular su Vercel con proxy `/api` (supera l'eseguibile Windows on-premise di ADR 0002) | 8 |
| Migrazioni | Changelog Liquibase `database/changelog-pg/` come fonte autorevole dello schema; applicato nella fase di rilascio, mai all'avvio | 8 |
| JSON | `snake_case`, ID interi, timestamp ISO 8601 | ADR 0003 |
| Autenticazione | Argon2id, access token JWT breve in memoria, refresh token ruotato in cookie HttpOnly | ADR 0004 |
| Primo accesso | Il primo responsabile si crea dalla pagina di accesso su un database vuoto | 7a |
| Backup | Affidati a Neon (ripristino a un punto nel tempo); `.arsis-save` rimosso | 8 |
| Orari | `timestamptz` nel database; l'API scambia gli orari di attività e lezioni come ora locale di `APP_TIMEZONE` | 8 |

## 3. Backend

### 3.1 Organizzazione

```text
backend/src/arsis/
├── main.py              # create_app(): middleware, router, SPA
├── core/                # config, database, contesto tenant, tipi colonna,
│                        # errori, sicurezza, request ID, log
├── associations/        # provisioning (arsis-provision) e cataloghi predefiniti
├── generated/           # modelli SQLAlchemy e DTO generati dallo schema (non modificare)
├── auth/  people/  catalogues/  activities/  school/
└── accounting/  dashboard/  settings/  audit/  …
```

Ogni modulo funzionale contiene, quando serve, `router.py` (HTTP), `schemas.py`
(DTO pubblici), `service.py` (casi d'uso e transazioni) e `repository.py` (query).

Regole:

- i router chiamano i servizi, non i repository;
- i servizi delimitano le transazioni con `transaction(session)`, che rifiuta una
  transazione già aperta; caricano i propri record dentro la transazione;
- i repository non contengono decisioni di dominio;
- i DTO pubblici derivano da `ApiModel` e restano distinti dai modelli generati;
- stack interamente sincrono: il carico non giustifica l'asincrono.

### 3.2 Configurazione

`Settings` (`core/config.py`) legge l'ambiente, il file `.env` della radice e il
profilo `ARSIS_ENV_FILE` (predefinito `.env.local`), con modello in `.env.example`
senza segreti. Variabili principali: `APP_ENV`, `APP_SECRET_KEY`, `DATABASE_URL`,
`PLATFORM_DATABASE_URL`, `MIGRATION_DATABASE_URL`, `DATABASE_POOL_SIZE`,
`ASSOCIATION_SLUG`, `ASSOCIATION_NAME`, `APP_TIMEZONE`, `SERVE_FRONTEND`,
`ALLOWED_ORIGINS`, `ACCESS_TOKEN_TTL`, `REFRESH_TOKEN_TTL`, `LOG_LEVEL`. In staging
e produzione una chiave d'esempio blocca l'avvio.

### 3.3 Contesto dell'associazione

Ogni dato di dominio appartiene a un'associazione. `core/tenant.py` imposta
`set_config('arsis.association_id', …, true)` all'inizio di ogni transazione di
sessione: il valore è locale alla transazione, quindi sicuro con il pooler Neon
(PgBouncer in transaction mode). Le policy RLS usano `arsis_current_association()`,
che è anche il default di `association_id`.

Per ora ogni richiesta lavora nell'associazione `ASSOCIATION_SLUG` (predefinita
`associazione`); uno slug sconosciuto non vede né scrive alcuna riga (fail closed).
Membership e cambio associazione sono il passo 6 del
[piano database](PIANO_DB_MULTITENANT.md#ordine-di-lavoro). Nessun dato persistente
va sul file system del container.

## 4. Database

### 4.1 Convenzioni

- PostgreSQL 18, driver `psycopg` 3 sincrono, pool piccolo (`DATABASE_POOL_SIZE`)
  davanti al pooler Neon, prepared statement automatici disattivati; transazioni brevi.
- Chiavi primarie `bigint` identity, `UNIQUE (association_id, id)` e FK composte
  sulle tabelle del tenant; nomi in `snake_case`.
- I servizi lavorano con stringhe ISO grazie ai tipi di `core/db_types.py`:
  timestamp tecnici `timestamptz` restituiti in UTC (`…Z`, `UtcTimestamp`); orari di
  dominio (`starts_at`/`ends_at` di attività e lezioni) `timestamptz` restituiti come
  ora locale di `APP_TIMEZONE` senza offset (`2026-11-08T20:45`, `LocalTimestamp`),
  mentre un valore senza offset in ingresso è interpretato in quel fuso; i primi
  dieci caratteri sono la data locale. JSON in `jsonb` (`JsonText`).
- Date di dominio `date`, scambiate come `YYYY-MM-DD` (`IsoDate`; orari `IsoTime`).
- Importi `numeric`, mai floating point: i modelli li leggono come
  `Numeric(scale=2)` e l'API li restituisce come stringa (`"180.50"`, tipo `Money`).
- Stati come stringhe con vincoli `CHECK`.
- Foreign key `RESTRICT`/`NO ACTION`; nessuna cascata sulle entità di dominio.

Colonne comuni delle tabelle principali: `created_at`, `created_by`,
`updated_at`, `updated_by`, `archived_at`, `archived_by`, `version`.

### 4.2 Archiviazione e concorrenza

- Le entità di dominio si **archiviano** (`archived_at`), non si cancellano; le
  viste operative le escludono, lo storico le conserva. Fanno eccezione i
  movimenti contabili, cancellabili e tracciati nell'audit.
- Le modifiche inviano la `version` letta; l'update verifica atomicamente ID e
  versione. Versione superata: `409 STALE_VERSION`; ID assente: `404`.
- Le scritture registrano l'audit nella stessa transazione.

### 4.3 Schema

Le tabelle sono definite in `database/changelog-pg/changes/` (baseline `0001`,
trigger `0002`, ruoli e RLS `0003`); l'elenco completo, con la classificazione fra
tabelle globali e del tenant, è nel [piano database](PIANO_DB_MULTITENANT.md).
Regole di dominio che lo schema o i servizi garantiscono:

| Area | Tabelle | Regole |
|---|---|---|
| Sicurezza | `associations`, `association_memberships`, `users`, `refresh_sessions` | tabelle globali, senza RLS; email univoca senza distinzione di maiuscole; refresh token solo come hash SHA-256 |
| Anagrafica | `people`, `person_roles`, `musicians`, `students`, `teachers`, `associated_contacts` | un ruolo attivo per tipo e persona; contatto associato diverso dalla persona e senza duplicati attivi |
| Cataloghi | `sections`, `instruments`, `musician_instruments` | nomi univoci fra gli attivi; ogni strumento ha una sezione; le sezioni del musicante derivano dagli strumenti; al massimo uno strumento principale |
| Attività | `activities`, `activity_participants` | coppia attività–persona univoca; i convocati sono materializzati e non cambiano se cambia il ruolo |
| Scuola | `courses`, `course_installment_templates`, `enrollments`, `enrollment_discounts`, `lessons`, `lesson_attendances` | insegnante con ruolo attivo; `annual_fee >= 0`; nessuna iscrizione attiva duplicata; giorno e orario del corso non generano lezioni |
| Contabilità | `accounting_categories`, `accounting_movements`, `accounting_opening_balances` | importo positivo; verso ammesso dalla categoria; un saldo iniziale per esercizio e conto |
| Sistema | `app_settings`, `audit_events` | nessun segreto nelle impostazioni; audit senza password, token o copie di dati personali |

Convocazione: alla creazione di un'attività vengono inseriti (`source = automatic`)
i musicanti attivi alla data; chi è rimosso viene archiviato e non torna con una
nuova convocazione, ma può essere riaggiunto a mano. Le presenze (`present`,
`absent` o vuoto = non registrata) valgono solo per partecipanti non archiviati.

Registro lezioni: propone gli allievi con iscrizione valida alla data della
lezione; le righe salvate restano storiche.

Movimenti contabili: il servizio verifica categoria attiva e verso; se la
categoria richiede un ruolo, persona con quel ruolo alla data; se richiede un
corso, corso non archiviato; per un allievo l'iscrizione al corso, per un
insegnante l'assegnazione al corso. Cambiare solo `is_highlighted` non ripete le
verifiche. Il saldo finale non è memorizzato: saldo iniziale + entrate − uscite.

### 4.4 Migrazioni e codice generato

- Il changelog (`database/changelog-pg/db.changelog-master.yaml` + formatted SQL in
  `changes/`) è l'unica fonte dello schema. FastAPI non usa `create_all()`.
- Ogni changeset ha ID stabile, autore, una sola responsabilità; quelli già
  applicati non si modificano, le correzioni sono nuovi changeset additivi.
- **Sviluppo:** `scripts/liquibase_pg.py update` applica il changelog come
  `arsis_owner` (Java 17+); `scripts/generate_backend_schema.py` rigenera
  `arsis/generated/` dalla reflection dello schema PostgreSQL. `association_id` è
  escluso dalla chiave primaria ORM e dai DTO di creazione e aggiornamento.
- **Rilascio:** `scripts/release.sh` (pre-deploy Railway) applica il changelog e
  poi `arsis-provision`; un errore ferma il deploy.
- **Coerenza:** i modelli generati contengono `SCHEMA_FINGERPRINT`;
  `generate_backend_schema.py --check` gira in CI su un database creato da zero.
- **Cataloghi predefiniti:** non stanno nelle migrazioni; li crea `arsis-provision`
  per ogni associazione (`associations/defaults.py`).

## 5. Contratto API

### 5.1 Convenzioni

- Prefisso `/api/v1`; documentazione OpenAPI su `/docs`; operation ID
  `{tag}_{funzione}`.
- Liste: `page` (da 1), `page_size` (25, massimo 100), `sort=campo` o
  `sort=-campo` su campi dichiarati; risposta `{"items": [...], "meta": {"page",
  "page_size", "total_items", "total_pages"}}`.
- Ogni risposta ha `X-Request-ID` (quello del client se valido, altrimenti un
  UUID), presente anche nei log e nell'audit.

Errori, sempre nella stessa forma:

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Risorsa non trovata: Persona",
    "details": {},
    "request_id": "7d248d4f-5c50-43ff-ac23-7dc3d0909856"
  }
}
```

`message` è presentabile all'utente; `code` serve al frontend per i casi noti.
Gli errori inattesi rispondono con un messaggio generico, i dettagli restano nei
log. Codici: `401` non autenticato, `404` assente, `409` conflitto di dominio o
versione, `422` validazione, `429` troppi tentativi.

### 5.2 Endpoint

Tutti richiedono un responsabile autenticato, tranne health, login, refresh,
logout e setup. "Archivia" è un `DELETE` che imposta `archived_at`.

| Area | Endpoint |
|---|---|
| Health | `GET /health/live`, `GET /health/ready` |
| Auth | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `GET`/`POST /auth/setup` |
| Persone | `GET`/`POST /people`, `GET`/`PATCH`/`DELETE /people/{id}`, `GET`/`POST /people/{id}/roles`, `PATCH`/`DELETE /people/roles/{role_id}` |
| Cataloghi | `GET`/`POST /sections`, `PATCH`/`DELETE /sections/{id}`; idem `/instruments` |
| Attività | `GET`/`POST /activities` (`q`, `starts_from`, `starts_to`), `GET`/`PATCH`/`DELETE /activities/{id}`, `GET`/`POST /activities/{id}/participants`, `DELETE /activities/{id}/participants/{person_id}`, `POST /activities/{id}/participants/musicians`, `PUT /activities/{id}/attendances`, `GET /activities/participations?person_id=` |
| Corsi | `GET`/`POST /courses`, `GET`/`PATCH`/`DELETE /courses/{id}` |
| Iscrizioni | `GET`/`POST /enrollments`, `GET`/`PATCH`/`DELETE /enrollments/{id}` |
| Lezioni | `GET`/`POST /lessons`, `GET`/`PATCH`/`DELETE /lessons/{id}`, `GET`/`PUT /lessons/{id}/attendances`, `GET /lessons/{id}/attendances/template`, `POST /lessons/{id}/attendances/import` |
| Contabilità | `GET`/`POST /accounting/categories`, `PATCH`/`DELETE /accounting/categories/{id}`; `GET`/`POST /accounting/movements` (anno, mese, conto, verso, categoria, persona, corso, `q`, `is_highlighted`), `PATCH`/`DELETE /accounting/movements/{id}`; `GET`/`PUT /accounting/opening-balances/{year}`; `GET /accounting/summary/{year}` |
| Dashboard | `GET /dashboard/summary?on=` |
| Configurazioni | `GET`/`PUT /settings/general`, `GET`/`POST /settings/responsible-users`, `PATCH /settings/responsible-users/{id}` |

Note:

- Le attività restituiscono `participant_count`, `present_count`, `absent_count`.
  `participants/musicians` aggiunge i musicanti attivi non ancora presenti, senza
  riaggiungere i rimossi a mano. Il filtro per date lavora sulla data locale.
- `dashboard/summary` alimenta Home e panoramica della Scuola: persone attive per
  ruolo, sezioni, corsi, iscrizioni, lezioni e presenze del mese, prossime
  cinque attività, lezioni del giorno, allievi per corso. Nessun dato contabile.
- `accounting/summary` dà per Banca e Cassa saldo iniziale, entrate, uscite e
  saldo finale, più i totali per categoria. Codici dedicati:
  `ACCOUNTING_CATEGORY_EXISTS`, `INVALID_ACCOUNTING_*`, `ACCOUNTING_COURSE_REQUIRED`.
- L'URL dell'archivio Google Drive è un'impostazione generale: il frontend lo
  apre direttamente, il backend non fa da proxy. La palette dei corsi è un dato
  del frontend (`core/config/course-colors.ts`).
- Il salvataggio delle presenze sostituisce in modo deterministico il registro:
  un retry non crea duplicati e l'import Excel è ripetibile.

## 6. Sicurezza

- **Password:** hash Argon2id (`pwdlib`), almeno 12 caratteri, mai nei log.
- **Sessione:** il login restituisce un access token JWT HS256 (15 minuti),
  tenuto solo in memoria dal frontend e inviato come Bearer. Il refresh token è
  opaco, in cookie `HttpOnly`, `SameSite=Lax` (anche `Secure` in staging e
  produzione), ruotato a ogni refresh e salvato solo come hash. Il logout revoca
  la sessione.
- **Utente:** ogni richiesta rilegge l'utente, quindi disattivazione e
  archiviazione hanno effetto subito. Un solo ruolo, `responsible`, verificato in
  modo centralizzato (`CurrentUser`).
- **Primo avvio:** `POST /auth/setup` crea il primo responsabile solo se non
  esistono utenti, con membership `admin` nell'associazione configurata
  (`ASSOCIATION_NOT_PROVISIONED` se `arsis-provision` non è stato eseguito);
  `arsis-bootstrap-admin` fa lo stesso da riga di comando.
- **Accessi falliti:** al massimo 5 per indirizzo e account e 20 per indirizzo in
  15 minuti, poi `429` con `Retry-After` (in memoria).
- **Chiave di firma:** `APP_SECRET_KEY`, casuale e obbligatoria in staging e
  produzione (segreto Railway).
- **Database:** l'API si collega come `arsis_app` (solo DML, soggetta a RLS);
  provisioning come `arsis_platform`; schema e migrazioni come `arsis_owner`.
- **Rete:** HTTPS su Vercel e Railway; CORS limitato a `ALLOWED_ORIGINS`.
- **Dati personali:** raccogliere solo i dati previsti, niente dati personali
  nei log, dati sintetici in sviluppo.

## 7. Frontend

### 7.1 Scelte

- Componenti standalone, `OnPush`, signals per lo stato locale, RxJS per le
  richieste; nessuno store globale.
- Router con lazy loading per area; guard di autenticazione.
- Moduli template-driven con `ngModel`; il backend resta la fonte autorevole
  delle validazioni.
- Servizi per feature che parlano con l'API; tipi TypeScript scritti a mano
  accanto al servizio.
- `authInterceptor`: aggiunge il Bearer, al `401` tenta un refresh e ripete la
  richiesta, altrimenti chiude la sessione. `apiErrorMessage()` mostra il
  `message` dell'API.
- Date locali con `core/time/local-datetime.ts` (`toOffsetIso`, `localDateKey`).
- Filtri importanti nei query parameter (ruolo, tipo, scheda contabile).

### 7.2 Struttura e routing

```text
frontend/src/
├── styles/            # tokens.css, global.css
└── app/
    ├── app.routes.ts
    ├── core/          # api, auth, config, health, layout (shell, navigation.ts), time
    ├── shared/ui/     # page header, card di dettaglio, filtri
    └── features/      # home, people, activities, school, archive, accounting, settings, auth
```

| Route | Pagina |
|---|---|
| `/login` | accesso o creazione del primo responsabile |
| `/home` | dashboard |
| `/people`, `/people/new`, `/people/:id` | anagrafica (`?role=` per i filtri) |
| `/activities`, `/activities/calendar`, `/activities/new`, `/activities/:id`, `/activities/:id/attendance` | attività (`?type=`) |
| `/school/courses`, `/school/enrollments`, `/school/lessons` (+ `/new`, `/:id`), `/school/lessons/:id/attendance` | scuola |
| `/archive` | collegamento Google Drive |
| `/accounting?tab=register\|balance` | prima nota e bilancio |
| `/settings`, `/settings/catalogues`, `/settings/accounting-categories` | configurazioni |

La shell ha topbar con le sei aree e sidebar dell'area attiva (`navigation.ts`).
Configurazioni ha una sidebar ma nessuna voce nella topbar: si apre dal menu
utente.

### 7.3 Design system

- `src/styles/tokens.css` deriva da [Design tokens v1.1](riferimenti/design-tokens.md):
  nessun colore di brand nei componenti, solo token semantici.
- Tema chiaro predefinito, override `[data-theme="dark"]`.
- Spaziatura su griglia 4 px; raggi e ombre solo da token.
- Colori dei corsi e degli avatar sono dati applicativi, non token di tema.
- Accessibilità: label esplicite, focus visibile, stati non affidati al solo
  colore, `prefers-reduced-motion` rispettato.

## 8. Deploy

- **API:** immagine `Dockerfile` (Python 3.14, Liquibase 5.0.3 con Java, driver JDBC
  PostgreSQL 42.7.13) su Railway; `railway.json` esegue `sh scripts/release.sh` come
  `preDeployCommand` (changelog, poi provisioning) e controlla `/health/ready`.
- **Frontend:** Vercel; `frontend/middleware.js` inoltra `/api` e `/health` a
  `BACKEND_URL`.
- **Ambienti:** staging = branch `dev` (Railway `arsis-staging`, Neon `dev`, preview
  Vercel); produzione = `master` (Neon `production`, production Vercel).
- **Backup:** ripristino a un punto nel tempo di Neon
  ([Backup e ripristino](operations/salvataggi.md)).

Procedura in [Rilascio](operations/rilascio.md).

## 9. Log, audit e health

- Log su stdout con request ID; stack trace solo nei log; niente password né token.
- `GET /health/live`: processo avviato. `GET /health/ready`: database
  raggiungibile. La shell mostra lo stato del database.
- Audit (`audit_events`, `arsis.audit.service`) nella stessa transazione per:
  persone e ruoli, partecipanti e presenze, corsi, iscrizioni, lezioni, cataloghi,
  configurazioni, responsabili, movimenti e categorie contabili.

## 10. Test e CI

- **Backend:** `pytest` con test unitari e di API sul database PostgreSQL
  `arsis_test`: la fixture `database` svuota le tabelle e crea l'associazione (senza
  cataloghi predefiniti); le sessioni usano `arsis_app`, quindi RLS è attiva. Alcuni
  test unitari di helper SQLAlchemy generici usano SQLite in memoria. Ruff e mypy strict.
- **CI** (`.github/workflows/ci.yml`, su ogni PR): servizio `postgres:18`, ruoli e
  database con `pg_bootstrap.py`, changelog applicato con l'immagine Docker su
  `arsis` e `arsis_test`; Ruff, mypy, pytest, `generate_backend_schema.py --check`;
  `npm ci` e build Angular.
- Mancano test frontend ed end-to-end: vedi [TODO](TODO.md).

Flussi end-to-end da coprire: accesso e primo avvio; persona con più ruoli;
contatto associato; strumenti e sezioni; attività con convocati e presenze;
corso, iscrizione e agevolazione; lezione e registro presenze; prima nota e
bilancio; archiviazione senza perdita dello storico; archivio Drive; isolamento
fra due associazioni.

## 11. Fuori perimetro tecnico

Microservizi, code e broker, event sourcing, GraphQL, WebSocket, app mobile
nativa, offline, integrazione API con Google Drive, schema o database separati per
associazione, generazione automatica di rate, crediti e compensi.
