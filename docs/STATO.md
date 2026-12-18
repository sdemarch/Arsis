# Arsis — Stato

_Aggiornato: 18 dicembre 2026 · versione `0.1.0`, non ancora rilasciata_

Cosa c'è oggi nell'applicazione. Cosa manca è in [TODO](TODO.md); i requisiti
completi in [Specifica funzionale](SPECIFICA_FUNZIONALE.md).

## In sintesi

- Tutte le aree della topbar e Configurazioni consumano l'API locale; non restano
  dati mock.
- Backend su PostgreSQL (Neon in staging e produzione, PostgreSQL 18 locale per
  sviluppo e test); Ruff e mypy puliti, test su PostgreSQL con RLS attiva; CI su
  ogni pull request.
- Webapp: API su Railway, frontend su Vercel; ogni richiesta lavora per ora in una
  sola associazione, scelta da `ASSOCIATION_SLUG`.
- Runtime locale, installer Windows, aggiornamenti dall'app e salvataggi
  `.arsis-save` sono stati rimossi.
- Mancano: seed e scelta fra più associazioni, test di isolamento ed end-to-end.

## Per area

| Area | Disponibile | Non ancora |
|---|---|---|
| **Accesso** | login, logout, refresh in cookie, primo responsabile dalla pagina di accesso, limite agli accessi falliti | recupero password |
| **Home** | persone attive per ruolo, prossime attività con i presenti registrati, lezioni del giorno, indicatori della scuola, accessi rapidi | — |
| **Soci** | anagrafica unica con ricerca e filtro per ruolo; scheda con dati personali, ruoli con date, contatti, note, totale rimborsi con dettaglio; archiviazione; stampa del libro soci in PDF (persone con ruolo Socio, anche concluso) con tutti i campi | contatti associati, dati specifici dei ruoli (tessera, quota, strumenti del musicante), foto, riattivazione dei record archiviati, corsi e presenze lezioni nella scheda |
| **Attività** | tipologie configurabili con colore (alla creazione dell’associazione prove, concerti, processioni); attività ricorrenti (settimanali su più giorni o mensili, con anteprima, modifica delle successive e interruzione della serie); elenco filtrato per tipo e calendario mensile; registro presenze aperto a tutte le persone attive, con ricerca e compilazione rapida; luogo collegato; rimborsi per presenza e chilometrici agli autisti (km A/R, maggiorazione per passeggero, pedaggio) registrati con la presenza; riepilogo rimborsi | elenco oltre 100 attività |
| **Obiettivi** | obiettivi configurabili su presenze per tipo, presenze totali e rimborsi maturati, con storico; traguardi raggiunti evidenziati, azzeramento per persona o per tutti che conserva l'eccedenza, annullamento dell'ultimo azzeramento; storico dei traguardi (raggiunto, azzerato, revocato) con data; traguardi raggiunti in Home | finestre temporali (anno sociale), collegamento con la prima nota |
| **Scuola** | corsi con colore, insegnante e tariffa; iscrizioni; lezioni manuali; registro presenze con modello e import Excel `.xlsx`; panoramica; agevolazioni configurabili (fratelli, età) con prezzo agevolato sull'iscrizione | piano rate proposto |
| **Archivio** | apertura della cartella Google Drive configurata | — |
| **Contabilità** | prima nota Banca e Cassa, categorie configurabili con regole su persona e corso, filtri ed evidenziazione, saldi iniziali, bilancio annuale per conto e categoria | tutto ciò che va oltre la prima nota (vedi TODO) |
| **Configurazioni** | nome organizzazione, URL Drive, tema predefinito, responsabili, catalogo dei ruoli (predefiniti rinominabili, personalizzati), strumenti e sezioni, categorie contabili, tipologie di attività, rimborsi attività per tipologia, luoghi | selettore del tema per utente |

## Piattaforma

| Ambito | Stato |
|---|---|
| Database | PostgreSQL 18, schema condiviso multi-tenant con FK composte e RLS, changelog `changelog-pg` 0001–0003; modelli e DTO generati da PostgreSQL ([Piano database](PIANO_DB_MULTITENANT.md)) |
| Tenant | contesto `arsis.association_id` impostato a ogni transazione; associazione fissa da configurazione; `arsis-provision` crea associazione e cataloghi predefiniti |
| API | convenzioni uniformi su errori, liste, versioni, request ID e audit ([Architettura §5](ARCHITETTURA.md#5-contratto-api)) |
| Migrazioni | Liquibase nella fase di rilascio Railway (`scripts/release.sh`), prima dell'avvio della nuova versione |
| Backup | ripristino a un punto nel tempo di Neon ([Backup e ripristino](operations/salvataggi.md)) |
| Sicurezza | Argon2id, JWT in memoria, refresh ruotato, `APP_SECRET_KEY` obbligatoria in staging e produzione, ruoli DB distinti |
| Distribuzione | Railway (immagine Docker) e Vercel; staging da `dev`, produzione da `master` ([Rilascio](operations/rilascio.md)) |
| Qualità | CI: Ruff, mypy, pytest su `postgres:18`, changelog da zero, controllo del codice generato, build Angular; nessun test frontend o end-to-end |

## Cronologia

| Fase | Contenuto |
|---|---|
| 0–1 | SQLite, backup consistente, package backend unico, Liquibase, codice generato, seed |
| 2–3 | fondamenta API (errori, paginazione, transazioni, audit, concorrenza) e autenticazione |
| 4–5 | anagrafica Persone e integrazione Angular di autenticazione, persone, attività e corsi |
| 6a–6f | attività, corsi, iscrizioni, catalogo strumenti e sezioni, lezioni, registro presenze con Excel |
| 6g–6i | percorsi dati e formato `.arsis-save`, runtime locale, configurazioni generali |
| 6j–6m | prima nota contabile, convocazione e presenze delle attività, cablaggio completo del frontend, calendario e dashboard |
| 7a | preparazione al rilascio: CI, migratore, primo avvio, chiave per installazione, limite agli accessi, launcher, exe e installer |
| 7b-1 | salvataggi dall'interfaccia (poi rimossi) |
| 8 | webapp: deploy Railway/Vercel, backend su PostgreSQL multi-tenant con RLS, rimozione di SQLite, runtime locale, installer e salvataggi |
