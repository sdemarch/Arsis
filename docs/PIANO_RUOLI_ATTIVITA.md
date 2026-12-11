# Piano — Ruoli speciali nelle attività

Stato: implementato sul branch `feature/config`.

## Obiettivo

In un'attività alcune persone hanno un ruolo speciale (Maestro, Capobanda, Presentatore…).
I ruoli sono un catalogo configurabile da Configurazioni → **Ruoli nelle attività**, si
assegnano nel registro presenze di ogni attività e possono avere una regola che maggiora il
rimborso di chi li ricopre.

Da non confondere con i ruoli delle persone (`role_types`, RB-21): quelli descrivono chi è
una persona nell'associazione, questi cosa fa in una singola attività.

## Decisioni

| Tema | Decisione |
|---|---|
| Titolari | Al più **una persona per ruolo** in ogni attività; ogni ruolo può restare vuoto. Una persona può ricoprire più ruoli. |
| Chi | Chiunque compaia nel registro presenze (persone attive e archiviate con presenza registrata). |
| Regola | Facoltativa: percentuale (fino a 1000%) o importo fisso in euro. |
| Base della percentuale | Solo la **quota di presenza** del tipo di attività; carburante e pedaggi sono spese e restano esclusi. |
| Presenza | La maggiorazione spetta solo ai presenti. Un ruolo si può assegnare prima di registrare la presenza. |
| Più ruoli | Le maggiorazioni si sommano, ciascuna calcolata sulla quota di presenza. |
| Istantanea | Come gli altri rimborsi (RB-18) la maggiorazione è fissata quando si salvano presenze o ruoli. Cambiare la regola non tocca gli importi già registrati; cambiare il titolare ricalcola solo la maggiorazione delle persone coinvolte, sulla quota già registrata. Il ricalcolo per cambio di tipo o luogo la aggiorna con il resto. |
| Archiviazione | Sempre possibile. Il ruolo non si assegna più, ma resta visibile (e azzerabile) nelle attività in cui è assegnato, con la maggiorazione registrata. |
| Persona predefinita | Facoltativa, scelta tra le persone attive. Nel registro presenze di un'attività ancora senza presenze registrate, i ruoli vuoti la propongono come modifica da salvare; si può cambiare o togliere prima di salvare. Una volta registrate le presenze non viene più proposta: un ruolo vuoto è stato lasciato vuoto di proposito. |
| Ruoli iniziali | Il changeset inserisce Maestro, Capobanda e Presentatore senza maggiorazione. |

## Modello dati (changeset `0019-activity-roles`)

- `activity_roles`: nome (unico tra gli attivi), descrizione, `bonus_type`
  (`fixed`/`percentage`) e `bonus_value` (entrambi nulli o entrambi valorizzati), ordine,
  audit, archiviazione, versione.
- `activity_role_assignments`: attività, ruolo, persona; `UNIQUE (activity_id, role_id)`.
- `activity_participants.refund_role_bonus_amount`: istantanea della maggiorazione, inclusa
  nel totale del rimborso.

Changeset `0020-activity-role-default-person`: `activity_roles.default_person_id`
(facoltativo, chiave esterna verso `people`).

## API

| Metodo | Percorso | Scopo |
|---|---|---|
| GET | `/activity-roles?include_archived=` | Catalogo in ordine. |
| POST / PATCH / DELETE | `/activity-roles[/{id}]` | Crea, modifica (versione), archivia. Per togliere la regola si inviano `bonus_type` e `bonus_value` nulli. |
| GET | `/activities/{id}/roles` | Ruoli dell'attività con il titolare. |
| PUT | `/activities/{id}/attendances` | Ora accetta anche `roles: [{role_id, person_id\|null}]`, salvati nella stessa transazione delle presenze; i ruoli non elencati restano invariati. |

Le risposte di registro, attività e partecipazioni riportano la maggiorazione dei ruoli
(`refund_role_bonus_amount`, `reimbursement_role_bonus`) e, dove serve, i nomi dei ruoli
ricoperti. Nel riepilogo rimborsi la maggiorazione è sommata alla colonna del tipo di
attività (`rehearsal`, `concert`, `event`).

## Interfaccia

- Configurazioni → **Ruoli nelle attività**: elenco, modifica, archiviazione, regola.
- Registro presenze: riquadro «Ruoli speciali» con un menu per ruolo; i ruoli compaiono
  accanto al nome; «Salva presenze» salva anche i ruoli.
- Scheda attività e scheda persona: voce «Ruoli speciali». Nel riepilogo rimborsi la
  maggiorazione è compresa nella colonna del tipo di attività (Prove, Concerti, Processioni).
