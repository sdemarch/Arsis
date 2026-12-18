# Piano — Arsis web multi-tenant

Stato: in corso (18 dicembre 2026). Fase 1 completata: il backend gira solo su
PostgreSQL; deploy Railway/Vercel con migrazioni nella fase di rilascio attivo;
runtime locale, installer, autoaggiornamento e `.arsis-save` rimossi. Restano
identità multi-associazione (fase 2), sicurezza di rete e test in browser (fase 3) e
la verifica dei backup (fase 5). [Stato](STATO.md) e [Architettura](ARCHITETTURA.md)
descrivono l'app attuale. La parte database delle fasi 1 e 2 è dettagliata, con il
suo avanzamento, in [Piano database multi-tenant](PIANO_DB_MULTITENANT.md).

## Obiettivo e decisioni

Arsis diventa una webapp multi-associazione nel monorepo esistente: Angular su
Vercel, API FastAPI su Railway e PostgreSQL gestito da Neon. L'accesso avviene
tramite HTTPS. Si parte con database vuoti e dati dimostrativi: non è prevista
la migrazione dei database SQLite esistenti.

- PostgreSQL è il database di riferimento; SQLite può essere usato per test mirati,
  ma non costituisce una modalità di esercizio da mantenere.
- Non sono previste distribuzione on-premise, installer o release dell'eseguibile:
  runtime e funzionalità di aggiornamento locale sono stati rimossi.
- Export/import `.arsis-save` e relativi controlli UI e API sono stati rimossi.
  Backup e ripristino PostgreSQL restano responsabilità operative.
- Un utente può appartenere a più associazioni e cambiare contesto; sono previsti
  amministratori delle associazioni e super-admin globali distinti.
- Il frontend continua a chiamare `/api/v1` sul proprio origin: un proxy Vercel
  inoltra `/api/*` a Railway. Le credenziali restano fuori dal repository.
- Il primo obiettivo è uno staging di prova a basso costo; disponibilità, quote e
  condizioni dei piani gratuiti vanno verificate prima di ogni attivazione.

## 1. PostgreSQL e fondamenta

✅ Completata il 18 dicembre 2026 (passi 1–4 del piano database).

- Configurare il backend con `DATABASE_URL`, driver PostgreSQL e pool con parametri
  adatti al servizio; verificare TLS e compatibilità tra pooler Neon e connessioni.
- Separare o eliminare dipendenze SQLite: `PRAGMA`, percorso del file, backup,
  migratore integrato, seed e script di verifica. Conservare solo gli usi di test utili.
- Predisporre PostgreSQL per lo sviluppo locale, configurazione d'esempio senza
  segreti e un'immagine del backend avviabile anche fuori da Railway.
- Progettare uno schema iniziale PostgreSQL e un changelog Liquibase dedicato,
  partendo dall'attuale schema funzionale; non modificare i changeset storici
  già applicati né presumere che il loro SQL SQLite sia portabile.
- Decidere e implementare una fonte affidabile per i modelli SQLAlchemy e DTO:
  il generatore ora legge lo schema PostgreSQL con la reflection SQLAlchemy.
  Verificare che vincoli, indici, valori, seed e tipi siano equivalenti.
- Validare su PostgreSQL il comportamento delle query, date, importi, univocità,
  concorrenza e transazioni; i test SQLite non sostituiscono quelli PostgreSQL.

**Completato quando:** schema vuoto inizializzabile, API e test principali funzionanti
su PostgreSQL e generazione/verifica dei modelli ripetibile in CI.

## 2. Identità e isolamento delle associazioni

- Introdurre associazioni, utenti globali, membership e ruoli per associazione;
  definire unicità email, stati di utente/membership e permessi amministrativi.
- Aggiungere il contesto tenant a ogni dato di dominio, catalogo configurabile,
  impostazione e audit che appartiene a un'associazione. Classificare esplicitamente
  le tabelle globali, tra cui identità e sessioni, e il loro accesso.
- Garantire vincoli di unicità per tenant e chiavi esterne composte ove necessario,
  così da impedire relazioni fra dati di associazioni diverse anche nel database.
- Dopo login, proporre le membership disponibili e consentire la scelta e il cambio
  dell'associazione. L'eventuale ID richiesto dal client è solo una selezione: il
  backend verifica sempre identità, membership attiva e autorizzazioni, e ricava da
  queste il contesto autorizzato per ogni operazione.
- Centralizzare lo scope e verificare tutte le query, join, scritture, report, import,
  esportazioni e operazioni aggregate. Progettare RLS PostgreSQL come ulteriore
  difesa, verificando ruoli, pool e reset del contesto per transazione; non considerarla
  un sostituto dell'autorizzazione applicativa.
- Definire un provisioning controllato per super-admin e associazioni; disabilitare
  il bootstrap pubblico del primo responsabile e limitare le operazioni globali.
  Riesaminare revoca, cambio tenant, scadenze e rotazione delle sessioni.

**Completato quando:** test su PostgreSQL con almeno due tenant dimostrano che
letture, modifiche, riferimenti, report e operazioni amministrative non attraversano
i confini; revoca e cambio tenant hanno effetto immediato.

## 3. Webapp e sicurezza di rete

- Configurare Vercel per build Angular, fallback delle rotte SPA e proxy `/api/*`
  verso Railway, preservando percorso, metodi, intestazioni e `Set-Cookie`; verificare
  che il fallback SPA non intercetti le API. Conservare URL relativi nel frontend.
- Usare cookie refresh `HttpOnly`, `Secure` e `SameSite=Lax` in HTTPS con percorso
  coerente; verificare login, refresh, logout e protezione CSRF/origine attraverso il
  proxy. Limitare CORS a origini esplicite dove necessario.
- Assicurare che un access token sia associato al tenant autorizzato e che il cambio
  contesto non lasci dati del tenant precedente nella UI o nelle cache.
- Adattare UI e API alla selezione delle associazioni e ai rispettivi privilegi.
  Eliminare dalle interfacce le funzioni locali dismesse.
- Rivedere setup, segreti obbligatori, log privi di dati sensibili, proxy attendibili,
  limiti di accesso e comportamento con più istanze: il rate limiter attuale in memoria
  non fornisce un limite condiviso tra processi.

**Completato quando:** test in browser sul dominio Vercel coprono navigazione diretta,
login, refresh, logout, cambio tenant, errori API e isolamento, usando il proxy reale.

## 4. Deploy e migrazioni controllate

- Preparare servizio Railway con porta fornita dalla piattaforma, configurazione
  tramite ambiente, readiness `/health/ready` e liveness `/health/live`; verificare
  che build e contesto includano tutte le risorse necessarie.
- Configurare Vercel con root `frontend`, percorso di build effettivo e proxy per
  ciascun ambiente. Evitare che anteprime puntino inavvertitamente a produzione.
- Separare database e segreti di sviluppo, staging e futura produzione. Provisioning
  e accesso ai provider saranno eseguiti quando richiesti, senza credenziali nel Git.
- Eseguire Liquibase come fase unica e controllata del rilascio, prima di distribuire
  il backend compatibile; evitare migrazioni all'avvio di ogni replica. Gestire lock,
  errore e ripetizione, e preferire modifiche additive compatibili durante il rollout.
- Estendere la CI esistente con PostgreSQL, migrazioni da zero, controlli schema,
  test isolamento, backend e build frontend; eseguire smoke test dopo il deploy.
  Configurare deploy selettivi per componente solo dopo aver considerato le dipendenze
  tra backend, migrazioni e configurazioni condivise.
- Definire esplicitamente branch e protezioni di staging/produzione, versionamento,
  rollback applicativo e procedura di rilascio coordinato prima dell'automazione.

**Completato quando:** una modifica attraversa CI, migrazione, deploy e smoke test
in staging; un errore di migrazione impedisce il rilascio del backend dipendente.

## 5. Backup, ripristino e dismissioni

Dismissioni completate (18 dicembre 2026); resta la parte di backup e ripristino.

- Usare il recupero a un punto nel tempo offerto da Neon per incidenti recenti,
  verificando finestra e condizioni effettive del piano scelto. Prima di dati reali,
  definire frequenza, conservazione, destinazione protetta e responsabilità di backup
  indipendenti con `pg_dump`; provare periodicamente il ripristino con `pg_restore`
  su un database isolato e verificare dati, vincoli e versione dello schema.
- Liquibase gestisce migrazioni e rollback espliciti, non il backup dei dati. Prima
  di modifiche distruttive verificare un ripristino utilizzabile e documentare l'ordine
  di recupero database/applicazione e la possibile perdita di dati successivi al backup.
- Prima dell'uso reale definire obiettivi di perdita dati e tempi di ripristino,
  monitoraggio dei backup, limiti di spesa e alert; i tier di prova non garantiscono
  disponibilità o conservazione adeguate alla produzione.
- ✅ Rimuovere codice, API, UI, test, script, packaging e documentazione relativi a
  `.arsis-save`, runtime locale, autoaggiornamento e installer, dopo averne controllato
  le dipendenze. Aggiornare README, architettura, stato e istruzioni operative quando
  il comportamento sarà effettivamente cambiato.

**Completato quando:** il ripristino è collaudato, le funzioni locali dismesse non
sono più esposte e la documentazione descrive lo stato reale della webapp.
