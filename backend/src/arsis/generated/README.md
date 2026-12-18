# Codice generato dal database

`models.py` contiene i modelli SQLAlchemy e `schemas.py` i DTO Pydantic di
persistenza. Entrambi sono generati da `scripts/generate_backend_schema.py`, che
legge con la reflection SQLAlchemy lo schema PostgreSQL creato dal changelog
Liquibase (`database/changelog-pg/`).

Non modificare questi file a mano e non usare `Base.metadata.create_all()`: Liquibase
è l'unico proprietario dello schema. Per introdurre una modifica:

1. aggiungere un changeset in `database/changelog-pg/changes/` e registrarlo nel
   changelog master;
2. applicarlo dalla radice del progetto con `py -3.14 .\scripts\liquibase_pg.py update`;
3. rigenerare il codice con `py -3.14 .\scripts\generate_backend_schema.py`
   (connessione `MIGRATION_DATABASE_URL`, oppure `--url`);
4. versionare insieme changeset e file rigenerati. La CI verifica l'allineamento con
   `--check`.

Date, orari e JSON restano stringhe nei modelli tramite gli adattatori di
`arsis/core/db_types.py`. `association_id` non fa parte della chiave primaria ORM né
dei DTO di creazione e aggiornamento: lo imposta il database
(`arsis_current_association()`).

Le relazioni ORM e le regole di dominio non deducibili dallo schema vanno aggiunte in
moduli applicativi separati. Allo stesso modo, i DTO esposti dalle API possono
estendere o comporre quelli generati senza modificarli.
