# Rilascio

Arsis è una webapp: API su Railway (immagine `Dockerfile`), frontend su Vercel,
database su Neon. Eseguibile e installer Windows sono stati dismessi.

## Ambienti

| | Staging | Produzione |
|---|---|---|
| Branch git | `dev` | `master` |
| Railway | servizio `arsis-staging` | servizio di produzione |
| Neon | branch `dev` | branch `production` |
| Vercel | preview (branch `dev`) | production (`master`) |

Stessi ruoli (`arsis_owner/app/platform`) e stesso changelog in entrambi gli
ambienti. Su Vercel `frontend/middleware.js` inoltra `/api` e `/health` a
`BACKEND_URL` dell'ambiente.

Variabili Railway obbligatorie: `APP_ENV`, `APP_SECRET_KEY` (casuale, almeno 32
caratteri), `DATABASE_URL` (`arsis_app`, host `-pooler`), `PLATFORM_DATABASE_URL`
(`arsis_platform`), `MIGRATION_DATABASE_URL` (`arsis_owner`, host diretto),
`ASSOCIATION_SLUG`, `ASSOCIATION_NAME`, `ALLOWED_ORIGINS`. Su Neon sempre
`sslmode=require` e `channel_binding=require`. I segreti restano solo nelle
variabili di Railway, mai nel repository.

## Deploy

1. Unire le PR in `dev`: CI verde, deploy automatico in staging.
2. Verificare in staging (accesso, aree principali, `/health/ready`).
3. Unire `dev` → `master` per la produzione. Versione `MAJOR.MINOR.PATCH` in
   `backend/pyproject.toml` e `frontend/package.json`.

A ogni deploy Railway costruisce l'immagine (Python 3.14, Liquibase 5.0.3 con Java,
driver JDBC PostgreSQL 42.7.13) ed esegue il `preDeployCommand` di `railway.json`,
`sh scripts/release.sh`, prima di avviare la nuova versione:

1. `python scripts/liquibase_pg.py update`: applica i changeset mancanti come
   `arsis_owner`;
2. `arsis-provision`: crea, se manca, l'associazione `ASSOCIATION_SLUG` con i
   cataloghi predefiniti.

Entrambi sono idempotenti. Se uno fallisce il deploy si ferma e resta attiva la
versione precedente. Per questo i changeset devono restare additivi e compatibili
con la versione in esecuzione.

## Primo avvio di un ambiente

1. Ruoli e database sul branch Neon con `scripts/pg_bootstrap.py` (vedi
   [scripts/README.md](../../scripts/README.md)).
2. Variabili Railway come sopra; il primo deploy applica changelog e provisioning.
3. Il primo responsabile si crea dalla pagina di accesso (`/api/v1/auth/setup`),
   oppure con `arsis-bootstrap-admin` nel container; riceve il membership `admin`
   dell'associazione configurata.

## Backup e ripristino

Affidati a Neon: vedi [Backup e ripristino](salvataggi.md).
