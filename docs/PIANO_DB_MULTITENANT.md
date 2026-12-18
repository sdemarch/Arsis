# Piano — Database multi-tenant su Neon PostgreSQL

Stato: in corso — passi 1–4 completati (vedi [Ordine di lavoro](#ordine-di-lavoro)):
il backend gira solo su PostgreSQL, SQLite è stato rimosso. Prossimo: passo 5.
Dettaglia le fasi 1 e 2 di [Piano web SaaS](PIANO_WEB_SAAS.md) per la parte database.

## Contesto

- Progetto Neon `young-mouse-73031124`, PostgreSQL 18, due branch:
  `production` (default) e `dev` (figlio di `production`), usati rispettivamente da
  produzione e staging.
- Lo schema di partenza erano 21 changeset SQLite (36 tabelle, ID `INTEGER`,
  timestamp e date come testo, booleani `0/1`, `COLLATE NOCASE`, cataloghi e
  impostazioni seminati dentro le migrazioni), ora rimossi dal repository.
- Non si migrano dati SQLite: si parte da database vuoti più dati dimostrativi.

## Decisioni

| Tema | Decisione |
|---|---|
| Modello | **Schema unico condiviso**, colonna `association_id` su ogni tabella del tenant |
| Chiave tenant | `associations.id bigint` identity + `slug` univoco per URL/UI |
| Chiavi primarie | `bigint GENERATED ALWAYS AS IDENTITY`, globali (non per tenant) |
| Integrità tra tenant | `UNIQUE (association_id, id)` su ogni tabella tenant e **FK composte** `(association_id, x_id)` |
| Difesa in profondità | RLS PostgreSQL su tutte le tabelle tenant, contesto impostato per transazione |
| Scope applicativo | Centralizzato in SQLAlchemy (`with_loader_criteria` + valore di default), non affidato solo a RLS |
| Driver | `psycopg` 3 sincrono, SQLAlchemy 2.0 invariato |
| Connessioni | App: endpoint **pooled** (PgBouncer, transaction mode). Liquibase: endpoint **diretto** |
| Ruoli DB | `arsis_owner` possiede lo schema ed esegue Liquibase; `arsis_app` solo DML, senza `BYPASSRLS` |
| Migrazioni | Nuovo changelog Liquibase PostgreSQL con baseline consolidata; changelog SQLite rimosso |
| Seed | Cataloghi predefiniti fuori dalle migrazioni, creati dal provisioning di ogni associazione |
| Orari | Tutti gli istanti in `timestamptz`; per ora l'API scambia gli orari di attività e lezioni come ora locale di `APP_TIMEZONE` (vedi passo 4) |
| Ruoli utente | `admin` e `operator` per associazione; struttura pronta per permessi per area |
| Ambienti | PostgreSQL **locale** per sviluppo e test; branch Neon `dev` per lo staging, `production` per la produzione |

## 1. Classificazione delle tabelle

**Globali (nessun `association_id`, nessuna RLS):**

- `associations`: nuova. `id`, `slug`, `name`, `status` (`active|suspended`),
  colonne tecniche.
- `users`: identità globale; email univoca su `lower(email)`; nuovo
  `is_platform_admin boolean` per i super-admin.
- `association_memberships`: nuova. `(association_id, user_id)` univoco, `role`
  (`admin|operator`, `CHECK`), `status` (`active|suspended`), colonne tecniche.
  Globale perché serve al login per elencare le associazioni dell'utente;
  l'accesso è controllato dal backend. I permessi per area previsti in futuro
  (contabilità, scuola…) andranno in una tabella `membership_permissions
  (membership_id, area, level)` additiva, senza cambiare `role`; il backend
  controlla i permessi tramite un'unica funzione, così l'estensione non tocca i router.
- `refresh_sessions`: globale, con `association_id` corrente della sessione
  (nullable) per vincolare il refresh al tenant scelto.

**Del tenant (`association_id bigint NOT NULL REFERENCES associations`):** tutte
le altre: `people`, `families`, `person_roles`, `musicians`, `students`,
`teachers`, `associated_contacts`, `role_types`, `sections`, `instruments`,
`musician_instruments`, `places`, `activity_types`, `activity_series`,
`activities`, `activity_participants`, `activity_roles`,
`activity_role_assignments`, `courses`, `course_installment_templates`,
`enrollments`, `enrollment_discounts`, `discount_rules`, `lessons`,
`lesson_attendances`, `milestones`, `milestone_activity_types`,
`milestone_resets`, `milestone_achievements`, `accounting_categories`,
`accounting_movements`, `accounting_opening_balances`, `app_settings`.

Anche le tabelle figlie (es. `activity_participants`) portano `association_id`:
serve alle FK composte e permette policy RLS senza join.

**`audit_events`:** `association_id` nullable; `NULL` solo per eventi di
piattaforma (provisioning, gestione super-admin). La policy RLS mostra al tenant
solo le proprie righe.

Le colonne `created_by/updated_by/archived_by` restano FK semplici verso
`users(id)`, che è globale.

## 2. Regole di conversione dello schema

| SQLite (prima) | PostgreSQL |
|---|---|
| `INTEGER PRIMARY KEY` | `bigint GENERATED ALWAYS AS IDENTITY` + `UNIQUE (association_id, id)` |
| FK `x_id → t(id)` | `FOREIGN KEY (association_id, x_id) REFERENCES t (association_id, id)` |
| FK naturali `role_types.code`, `activity_types.code` | `UNIQUE (association_id, code)` e FK `(association_id, role_type)` |
| `app_settings` PK `key` | PK `(association_id, key)`, `value jsonb` |
| `milestone_activity_types` PK `(milestone_id, activity_type)` | PK `(association_id, milestone_id, activity_type)` |
| Indici univoci (`lower(name)`, numero progressivo, iscrizioni aperte, ruolo attivo…) | stessi indici parziali con `association_id` in testa |
| `UNIQUE (name)` di `accounting_categories`, `(fiscal_year, account)` dei saldi | prefissati con `association_id` |
| `COLLATE NOCASE` | indice su `lower(...)`; le query ordinano/filtrano con `lower()` |
| Timestamp tecnici testo `…Z` | `timestamptz`, default `now()` |
| Date di dominio `YYYY-MM-DD` | `date` |
| `starts_at` testo con offset | `timestamptz` in UTC (vedi sotto) |
| Importi `NUMERIC` | `numeric(12,2)` |
| Booleani `0/1` | `boolean` |
| Stati testo + `CHECK` | invariato |
| JSON in testo | `jsonb` |

**Orari in UTC.** Il database e l'API trattano solo istanti UTC (ISO 8601 con `Z`);
il browser converte nel proprio fuso. Conseguenze da gestire nel backend:

- i filtri “per giorno/mese” (calendario, dashboard, report) ricevono dal client
  limiti `from`/`to` già calcolati come istanti UTC, invece di confrontare i primi
  10 caratteri di `starts_at`;
- la generazione delle serie ricorrenti (`activities/recurrence.py`) e delle lezioni
  deve mantenere l'ora locale anche dopo un cambio d'ora legale: il client invia il
  proprio fuso IANA (es. `Europe/Rome`) insieme alla richiesta, usato solo per il calcolo;
- i PDF e gli export generati dal server che mostrano orari ricevono il fuso del
  client allo stesso modo;
- le date pure (`date`: nascita, iscrizione, movimenti contabili) restano date
  senza fuso.

Ogni indice non univoco esistente va rivisto: per le query tipiche
(“attività del tenant per data”) l'indice diventa `(association_id, starts_at)`.

Foreign key restano `RESTRICT`; unica cascata ammessa: `refresh_sessions → users`.

## 3. Ruoli, connessioni e RLS

```sql
-- eseguito da arsis_owner tramite Liquibase (changelog-pg/0003)
ALTER TABLE people ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON people TO arsis_app
  USING (association_id = arsis_current_association())
  WITH CHECK (association_id = arsis_current_association());
CREATE POLICY platform_access ON people TO arsis_platform USING (true) WITH CHECK (true);
```

- `arsis_current_association()` legge `arsis.association_id` e restituisce `NULL`
  se il valore manca o è vuoto (dopo una transazione il parametro resta `''`, che
  non si può convertire direttamente in `bigint`). Senza contesto nessuna riga è
  visibile e nessuna scrittura è possibile (**fail closed**).
- Le policy sono per ruolo: `arsis_platform` vede tutto grazie alla propria policy,
  senza `BYPASSRLS`; `arsis_owner` è proprietario delle tabelle e non è soggetto a RLS
  (niente `FORCE`), ma è usato solo da Liquibase.
- `audit_events`: `arsis_app` può solo leggere e inserire; gli eventi senza
  associazione (login, piattaforma) sono scrivibili ma mai leggibili dal tenant.
- `association_id` ha `DEFAULT arsis_current_association()` come rete di sicurezza;
  il codice applicativo lo imposta comunque in modo esplicito.
- Il backend imposta il contesto **all'inizio di ogni transazione** con
  `SELECT set_config('arsis.association_id', :id, true)` (locale alla transazione).
  È l'unica forma sicura con PgBouncer in transaction mode: un `SET` di sessione
  passerebbe ad altre richieste sulla stessa connessione fisica.
- Operazioni di piattaforma (provisioning, report super-admin) usano `arsis_platform`
  in un percorso di codice dedicato, mai dalle richieste ordinarie del tenant.
- Connessioni (modello in `.env.example`):
  - `DATABASE_URL`: `arsis_app`; su Neon host `-pooler`;
  - `PLATFORM_DATABASE_URL`: `arsis_platform`;
  - `MIGRATION_DATABASE_URL`: `arsis_owner`, connessione diretta, per Liquibase e la
    generazione dei modelli;
  - `TEST_DATABASE_URL`: `arsis_app` sul database `arsis_test`.
  
  Su Neon sempre `sslmode=require` e `channel_binding=require`. Con psycopg 3
  disattivare i prepared statement automatici (`prepare_threshold=None`) per non
  dipendere dal supporto del pooler.
- Ruoli e database si creano con `scripts/pg_bootstrap.py` (idempotente), che legge
  `PG_ADMIN_URL` e le password dei tre ruoli dall'ambiente.
- Password dei ruoli solo in `.env` locale e nei segreti di Railway/CI.

**Trigger.** I controlli sui ruoli dei trigger SQLite diventano funzioni PL/pgSQL
(`changelog-pg/0002`). Il trigger delle lezioni non verifica più la data del ruolo
docente, perché `starts_at` è in UTC e il giorno locale lo conosce solo il client:
controlla che il ruolo esista ed sia attivo, mentre la data la verifica il servizio.

## 4. Backend

1. **Engine** (`core/database.py`): rimuovere `PRAGMA` e `check_same_thread`;
   pool ridotto (es. `pool_size=5`, `max_overflow=5`, `pool_pre_ping=True`) perché il
   pooling vero lo fa Neon; tenere conto del risveglio del compute dopo la sospensione.
2. **Contesto tenant**: `contextvar` `current_association_id` popolata dalla
   dependency di autenticazione; listener `Session.after_begin` che esegue
   `set_config(...)` e solleva un errore se una sessione tenant parte senza contesto.
3. **Scope ORM**: mixin `TenantScoped` sui modelli del tenant ed evento
   `do_orm_execute` con `with_loader_criteria(TenantScoped, association_id == ctx)`;
   `before_flush` imposta `association_id` sui nuovi oggetti e rifiuta valori diversi.
4. **Numero progressivo dei soci** e altri contatori calcolati con `max()+1`:
   oggi bastava il writer unico di SQLite; su PostgreSQL servono un lock per tenant
   (`SELECT … FROM associations WHERE id = :t FOR UPDATE`) o una tabella contatori,
   più il vincolo univoco `(association_id, progressive_number)` come garanzia.
5. **Generatore** (`scripts/generate_backend_schema.py`): leggere lo schema con la
   reflection SQLAlchemy da PostgreSQL invece di `sqlite_master`, gestendo FK
   composte, `timestamptz`, `date`, `jsonb`, `numeric`; generare il mixin
   `TenantScoped` per le tabelle con `association_id`. `--check` resta usabile in CI.
6. ✅ **Rimozioni** collegate (vedi piano SaaS): backup SQLite, migratore integrato,
   `.arsis-save`, modalità manutenzione locale.

## 5. Liquibase

- Nuovo albero `database/changelog-pg/` con `db.changelog-master.yaml` e changeset
  SQL formattati (`--liquibase formatted sql`, `dbms:postgresql`).
- `0001-baseline.sql`: schema completo equivalente allo stato attuale (0001–0021)
  già multi-tenant; `0002-roles-and-rls.sql`: ruoli, `GRANT`, policy RLS;
  i changeset successivi solo additivi.
- Driver JDBC PostgreSQL al posto di `sqlite-jdbc`; `liquibase-pg.properties.example`
  con URL diretto `jdbc:postgresql://…/arsis?sslmode=require` e utente `arsis_owner`.
- Il changelog SQLite è stato rimosso insieme al codice SQLite (passo 4).
- Verifica dello schema per PostgreSQL (il vecchio `verify_schema.py` SQLite è
  stato rimosso): ogni tabella tenant ha `association_id NOT NULL`, RLS abilitata e
  forzata, policy presente, `UNIQUE (association_id, id)`, e nessuna FK verso una
  tabella tenant è a colonna singola.

## 6. Provisioning e dati dimostrativi

- ✅ `arsis-provision [--slug] [--name]` (`arsis.associations.provisioning`),
  idempotente, come `arsis_platform`: crea l'associazione e i cataloghi predefiniti
  che prima inserivano le migrazioni SQLite (`app_settings`, `role_types`,
  `activity_types`, `sections`, `instruments`, `activity_roles`,
  `accounting_categories`). I valori vivono in `arsis/associations/defaults.py`.
  Gira a ogni deploy dopo Liquibase (`scripts/release.sh`).
- ✅ Il primo membership `admin` lo crea il flusso di setup del primo utente
  (`/api/v1/auth/setup` o `arsis-bootstrap-admin`), che fallisce con
  `ASSOCIATION_NOT_PROVISIONED` se l'associazione non esiste.
- Da fare: provisioning di altre associazioni da parte del super-admin (niente
  endpoint pubblico di bootstrap).
- Il seed di sviluppo, da riscrivere (il vecchio `arsis.dev.seed` SQLite è stato
  rimosso), crea **due** associazioni con dati intenzionalmente sovrapposti (stessi
  nomi, codici, numeri progressivi) per rendere visibili le perdite tra tenant.

## 7. Ambienti e flusso di lavoro

- **PostgreSQL locale** (stessa major di Neon, 18): sviluppo quotidiano e test.
  Database `arsis` e `arsis_test`, stessi tre ruoli di Neon, così grant e RLS si
  comportano come in remoto. Connessione in `.env` (`DATABASE_URL`,
  `DATABASE_URL_UNPOOLED` uguali in locale, nessun pooler).
- **Neon `dev`**: database dello staging (Railway `arsis-staging`, branch git `dev`),
  stesso database e stessi ruoli, schema applicato solo tramite Liquibase (mai DDL
  manuale dalla console o dall'MCP). È il primo posto dove si verifica il
  comportamento con il pooler PgBouncer.
- **Neon `production`**: database della produzione (branch git `master`), stessi
  ruoli e stesso changelog.
- In entrambi il changelog lo applica il rilascio Railway (`scripts/release.sh`).
- La CI usa un servizio `postgres:18` nel runner; branch Neon effimeri restano
  possibili (`neon.ts` imposta già `ttl: 7d` sui nuovi branch).

## 8. Test

- ✅ Fixture pytest `database` sul database locale `arsis_test` (changelog applicato
  prima dei test): svuota le tabelle e crea l'associazione senza cataloghi
  predefiniti; le sessioni usano `arsis_app`, quindi RLS è attiva.
- Suite di isolamento con due tenant:
  - letture, ricerche, report e PDF del tenant A non contengono righe di B;
  - update/archiviazione di un ID di B dal contesto A → `404`;
  - insert con riferimento a una persona/corso di B → violazione FK composta;
  - sessione `arsis_app` senza contesto → zero righe e insert rifiutati;
  - vincoli univoci per tenant (stesso nome sezione o stesso numero socio in A e B);
  - cambio tenant o revoca del membership → token precedente rifiutato.
- Test di concorrenza sul numero progressivo.

## Ordine di lavoro

1. ✅ **Ruoli e database** — `scripts/pg_bootstrap.py`; profili `.env.local` e
   `.env.neon-dev` (modello in `.env.example`).
2. ✅ **Baseline PG** — `changelog-pg` 0001–0003 applicato con `scripts/liquibase_pg.py`
   ovunque (vedi tabella sotto). Smoke test di isolamento superato in locale.
   Resta da fare: `verify_schema` per PostgreSQL (rimandato al passo 7).
3. ✅ **Generatore** da PostgreSQL (18 dicembre 2026) —
   `scripts/generate_backend_schema.py` usa la reflection SQLAlchemy
   (`MIGRATION_DATABASE_URL` o `--url`), `--check` in CI. Date, orari e JSON restano
   stringhe nei modelli tramite `core/db_types.py` (`UtcTimestamp`, `LocalTimestamp`,
   `IsoDate`, `IsoTime`, `JsonText`); `association_id` escluso dalla chiave primaria
   ORM e dai DTO di creazione e aggiornamento (default del database).
4. ✅ **Engine e contesto tenant** (18 dicembre 2026) — engine `psycopg` con pool
   `DATABASE_POOL_SIZE` e senza prepared statement automatici; `core/tenant.py`
   imposta `set_config('arsis.association_id', …, true)` all'inizio di ogni
   transazione; ogni richiesta lavora nell'associazione `ASSOCIATION_SLUG` (slug
   sconosciuto: fail closed). API e test girano su PostgreSQL; rimossi SQLite,
   migratore integrato, backup, `.arsis-save`, modalità manutenzione, aggiornamenti,
   runtime locale e installer. Provisioning anticipato (vedi §6) e deploy
   Railway/Vercel con `scripts/release.sh`.
   Differenze rispetto al piano: lo scope ORM esplicito (`with_loader_criteria`,
   `before_flush`) non è ancora introdotto, l'isolamento si basa su RLS e sul default
   di `association_id`; gli orari di attività e lezioni restano in ora locale
   nell'API (`APP_TIMEZONE`, predefinito `Europe/Rome`, es. `2026-05-10T20:45`)
   invece che in UTC convertito dal browser.
5. ⏭ **Seed a due tenant, contatori per tenant.** ← prossimo passo
6. **Identità**: membership, scelta e cambio associazione, `association_id` nel token
   e nella sessione di refresh, super-admin.
7. **Suite di isolamento** (pytest, a partire dallo smoke test), `verify_schema` PG e CI.

Ogni passo lascia `dev` utilizzabile; RLS è attiva fin dal passo 2, così le query
senza scope emergono subito nei test invece che in produzione.

### Stato degli ambienti (18 dicembre 2026)

| Ambiente | Database | Ruoli | Changelog | Note |
|---|---|---|---|---|
| PostgreSQL locale 18 (Docker) | `arsis`, `arsis_test` | `arsis_owner/app/platform` | 0001–0003 | profilo `.env.local`; sviluppo e test |
| Neon `dev` (`br-withered-morning-bhr5dx8g`) | `arsis` | `arsis_owner/app/platform`, creati via SQL (nessuna appartenenza a `neon_superuser`) | 0001–0003 | staging (Railway `arsis-staging`, branch git `dev`); profilo `.env.neon-dev` |
| Neon `production` | `arsis` | `arsis_owner/app/platform` | 0001–0003 | produzione (branch git `master`) |

Note operative emerse:

- Liquibase 5 richiede Java 17+: impostare `ARSIS_JAVA_HOME` (il `JAVA_HOME` di
  sistema può puntare a Java 8). Il driver JDBC PostgreSQL si installa con
  `database\.lpm\lpm.exe install`; l'immagine Docker include già Liquibase 5.0.3,
  Java e il driver 42.7.13.
- `.env` è riscritto da `neon checkout`: verificare `NEON_BRANCH` prima di lanciare
  il bootstrap su Neon, che usa `DATABASE_URL_UNPOOLED` di `.env` come admin.
- Su Neon l'admin non è superuser: il bootstrap gli concede `SET` (senza `INHERIT`) su
  `arsis_owner` per assegnare la proprietà del database.

## Decisioni prese (16 dicembre 2026)

- Orari in UTC nel database; conversione nel browser (per ora rinviata: vedi passo 4).
- ID `bigint` sequenziali: il volume previsto non giustifica gli UUID.
- Ruoli `admin|operator`, con permessi per area aggiungibili in seguito.
- PostgreSQL locale per sviluppo e test.
