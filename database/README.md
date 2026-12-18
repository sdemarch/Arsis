# Database Arsis

## PostgreSQL (webapp multi-tenant)

Lo schema PostgreSQL vive in `changelog-pg/` (changeset 0001–0003) ed è descritto
in [Piano database multi-tenant](../docs/PIANO_DB_MULTITENANT.md). È l'unico
changelog: il vecchio schema SQLite è stato rimosso.

Profili di connessione (non versionati, modello in `.env.example`): `.env.local`
per PostgreSQL locale (predefinito), `.env.neon-dev` per il branch Neon `dev`,
selezionato con `$env:ARSIS_ENV_FILE = ".env.neon-dev"`.

```powershell
# una volta per server: ruoli e database
$env:PG_ADMIN_URL = "postgresql://postgres:...@localhost:5432/postgres"
py -3.14 .\scripts\pg_bootstrap.py

# driver JDBC (liquibase.json) e migrazioni; Liquibase 5 richiede Java 17+
.\database\.lpm\lpm.exe install
$env:ARSIS_JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-21.0.12.101-hotspot"
py -3.14 .\scripts\liquibase_pg.py update
py -3.14 .\scripts\liquibase_pg.py update --url-var TEST_MIGRATION_DATABASE_URL
```

`liquibase_pg.py` passa URL e credenziali del profilo a Liquibase tramite variabili
d'ambiente: nessuna password in file di proprietà o nella cronologia dei comandi.

## Aggiornare lo schema

1. Creare un nuovo changeset in `changelog-pg/changes/NNNN-descrizione.sql`
   (`--liquibase formatted sql`, `--changeset arsis:NNNN-...`) e registrarlo in
   `changelog-pg/db.changelog-master.yaml`. I changeset già applicati non si
   modificano; ogni tabella del tenant ha `association_id`, FK composte e RLS.
2. Applicarlo e rigenerare il codice backend:

   ```powershell
   py -3.14 .\scripts\liquibase_pg.py update
   py -3.14 .\scripts\liquibase_pg.py update --url-var TEST_MIGRATION_DATABASE_URL
   py -3.14 .\scripts\generate_backend_schema.py
   ```

L'esecuzione di Liquibase è idempotente: applica soltanto i changeset non ancora
registrati. In staging e produzione il changelog lo applica il rilascio Railway
(`scripts/release.sh`), mai a mano dalla console Neon.

## Codice backend generato

I file prodotti da `scripts/generate_backend_schema.py`, che legge lo schema
PostgreSQL con la reflection SQLAlchemy (connessione `MIGRATION_DATABASE_URL` o
`--url`), sono:

- `backend/src/arsis/generated/models.py`: modelli SQLAlchemy;
- `backend/src/arsis/generated/schemas.py`: DTO Pydantic di creazione,
  aggiornamento e lettura;
- `backend/src/arsis/generated/__init__.py`: esportazioni comuni.

Questi file riportano un fingerprint dello schema e non vanno modificati a mano.
Le modifiche manuali verrebbero sovrascritte alla generazione successiva.

Liquibase rimane l'unico proprietario dello schema: non utilizzare
`Base.metadata.create_all()`.

Date, orari e JSON restano stringhe nei modelli grazie agli adattatori di
`backend/src/arsis/core/db_types.py`; `association_id` è escluso dalla chiave
primaria ORM e dai DTO di creazione e aggiornamento (lo imposta il default del
database, `arsis_current_association()`). Relazioni ORM, comportamenti applicativi e
regole di dominio non deducibili dal database vanno definiti in moduli separati.

I DTO generati rappresentano il livello di persistenza. I DTO pubblici delle API
possono comporli o estenderli, ma devono definire separatamente autorizzazioni,
campi esposti e validazioni di dominio.

## Controlli

Verificare che modelli e DTO versionati siano aggiornati:

```powershell
py -3.14 .\scripts\generate_backend_schema.py --check
```

Il comando termina con un codice di errore se almeno un file generato non
corrisponde allo schema corrente; la CI lo esegue su un database creato da zero.

## Flusso da versionare

Ogni modifica strutturale deve essere committata includendo insieme:

1. il nuovo changeset Liquibase e l'aggiornamento del changelog master;
2. i modelli SQLAlchemy e i DTO Pydantic rigenerati;
3. gli eventuali valori predefiniti del provisioning
   (`backend/src/arsis/associations/defaults.py`);
4. gli eventuali test interessati.
