# Backup e ripristino

L'export/import `.arsis-save` (Configurazioni → Salvataggi), le copie SQLite
automatiche e la modalità manutenzione sono stati rimossi con il passaggio a
PostgreSQL.

Backup e ripristino sono responsabilità operative su Neon:

- **ripristino a un punto nel tempo** del branch (`production` o `dev`) entro la
  finestra di conservazione del piano Neon;
- **branch** da un istante passato per ispezionare o recuperare dati senza toccare
  il branch attivo;
- prima di dati reali: backup indipendenti con `pg_dump` e prove periodiche di
  ripristino con `pg_restore` su un database isolato (vedi
  [Piano web SaaS §5](../PIANO_WEB_SAAS.md#5-backup-ripristino-e-dismissioni)).

Liquibase gestisce lo schema, non i dati: prima di un changeset distruttivo
verificare di avere un punto di ripristino utilizzabile.
