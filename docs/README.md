# Documentazione Arsis

| Documento | Per sapere |
|---|---|
| [Stato](STATO.md) | cosa c'è oggi, area per area |
| [TODO](TODO.md) | cosa manca e in che ordine |
| [Specifica funzionale](SPECIFICA_FUNZIONALE.md) | cosa deve fare il prodotto: requisiti, regole di business, criteri di accettazione |
| [Architettura](ARCHITETTURA.md) | come è costruito e perché: decisioni, database, API, sicurezza, frontend, runtime |
| [Piano web SaaS](PIANO_WEB_SAAS.md) | evoluzione prevista verso PostgreSQL e webapp multi-tenant |
| [Piano database multi-tenant](PIANO_DB_MULTITENANT.md) | schema PostgreSQL condiviso, RLS, ambienti locale/Neon, avanzamento dei passi |
| [Sviluppo locale](operations/sviluppo.md) | installare, inizializzare il database, avviare, aggiungere changeset |
| [Rilascio Windows](operations/rilascio.md) | build, pubblicazione, collaudo e supporto dell'installer |
| [Salvataggi e backup](operations/salvataggi.md) | formato `.arsis-save`, export/import, ripristino |
| [Design tokens v1.1](riferimenti/design-tokens.md) | riferimento visivo da cui deriva `tokens.css` |

Regole: quando una funzione è completata aggiornare Stato e TODO nella stessa
PR; le decisioni tecniche nuove vanno nella tabella di
[Architettura §2](ARCHITETTURA.md#2-decisioni).
