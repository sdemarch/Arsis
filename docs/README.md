# Documentazione Arsis

| Documento | Per sapere |
|---|---|
| [Stato](STATO.md) | cosa c'è oggi, area per area |
| [TODO](TODO.md) | cosa manca e in che ordine |
| [Specifica funzionale](SPECIFICA_FUNZIONALE.md) | cosa deve fare il prodotto: requisiti, regole di business, criteri di accettazione |
| [Architettura](ARCHITETTURA.md) | come è costruito e perché: decisioni, database, API, sicurezza, frontend, deploy |
| [Piano web SaaS](PIANO_WEB_SAAS.md) | evoluzione verso la webapp multi-tenant su PostgreSQL |
| [Piano database multi-tenant](PIANO_DB_MULTITENANT.md) | schema PostgreSQL condiviso, RLS, ambienti locale/Neon, avanzamento dei passi |
| [Sviluppo locale](operations/sviluppo.md) | installare, preparare PostgreSQL, avviare, aggiungere changeset |
| [Rilascio](operations/rilascio.md) | ambienti staging/produzione, deploy Railway e Vercel, primo avvio |
| [Backup e ripristino](operations/salvataggi.md) | ripristino Neon a un punto nel tempo, `pg_dump` |
| [Design tokens v1.1](riferimenti/design-tokens.md) | riferimento visivo da cui deriva `tokens.css` |

Regole: quando una funzione è completata aggiornare Stato e TODO nella stessa
PR; le decisioni tecniche nuove vanno nella tabella di
[Architettura §2](ARCHITETTURA.md#2-decisioni).
