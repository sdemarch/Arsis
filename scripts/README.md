# Script

Questa cartella contiene automazioni ripetibili per sviluppo, CI e rilascio. Gli
script non incorporano segreti: leggono le connessioni dall'ambiente o dal profilo
selezionato (`ARSIS_ENV_FILE`, predefinito `.env.local`; modello in `.env.example`).

| Script | Uso |
|---|---|
| `pg_bootstrap.py` | crea ruoli `arsis_owner/app/platform` e database (`arsis`, `arsis_test`); idempotente |
| `liquibase_pg.py` | esegue Liquibase su `database/changelog-pg/` come `arsis_owner` |
| `generate_backend_schema.py` | rigenera modelli SQLAlchemy e DTO Pydantic dallo schema PostgreSQL |
| `release.sh` | fase di rilascio Railway: changelog e provisioning |

## Ruoli e database

Una volta per server (PostgreSQL locale o branch Neon), con una connessione
amministrativa e le password dei tre ruoli (`ARSIS_OWNER_PASSWORD`,
`ARSIS_APP_PASSWORD`, `ARSIS_PLATFORM_PASSWORD`):

```powershell
$env:PG_ADMIN_URL = "postgresql://postgres:...@localhost:5432/postgres"
py -3.14 .\scripts\pg_bootstrap.py
```

Senza file di profilo (CI) tutte le variabili vengono dall'ambiente del processo.

## Migrazioni

Liquibase 5 richiede Java 17 o superiore (`ARSIS_JAVA_HOME` o `JAVA_HOME`). Lo script
legge `MIGRATION_DATABASE_URL` (o la variabile indicata con `--url-var`) e la passa a
Liquibase tramite variabili d'ambiente:

```powershell
py -3.14 .\scripts\liquibase_pg.py update
py -3.14 .\scripts\liquibase_pg.py update --url-var TEST_MIGRATION_DATABASE_URL
py -3.14 .\scripts\liquibase_pg.py status
```

`liquibase update` è idempotente: applica soltanto i changeset non ancora registrati.

## Modelli SQLAlchemy e DTO Pydantic

I file in `backend/src/arsis/generated/` derivano dallo schema PostgreSQL migrato e
non vanno modificati a mano. Il generatore si collega con `MIGRATION_DATABASE_URL`
(oppure `--url`):

```powershell
py -3.14 .\scripts\generate_backend_schema.py
py -3.14 .\scripts\generate_backend_schema.py --check   # usato in CI
```

Liquibase resta l'unica fonte autorizzata a creare o modificare lo schema. I modelli
generati non devono essere usati con `Base.metadata.create_all()`. Eventuali DTO API
con validazioni o campi esposti differenti vanno definiti nei rispettivi moduli
funzionali, eventualmente riutilizzando i DTO di persistenza generati.

## Rilascio

`release.sh` è il `preDeployCommand` di Railway (`railway.json`): esegue
`python scripts/liquibase_pg.py update` e poi `arsis-provision` dentro l'immagine
Docker, prima che la nuova versione parta. Un errore ferma il deploy. Dettagli in
[Rilascio](../docs/operations/rilascio.md).
