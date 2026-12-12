import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { apiErrorMessage } from '../../core/api/api-error';
import { BackLinkComponent } from '../../shared/ui/back-link.component';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';
import { PersonPickerComponent } from '../people/person-picker.component';
import { Person } from '../people/people.service';
import { ActivityRole, ActivityRolesService, RoleBonusType, roleBonusLabel } from './activity-roles.service';

type BonusChoice = RoleBonusType | 'none';

interface RoleDraft {
  name: string;
  description: string;
  bonus_type: BonusChoice;
  bonus_value: string;
  default_person: { id: number; name: string } | null;
}

const emptyDraft = (): RoleDraft => ({ name: '', description: '', bonus_type: 'none', bonus_value: '', default_person: null });

/** Special roles assigned in the attendance register of an activity, with their reimbursement rule. */
@Component({
  selector: 'arsis-activity-roles-page',
  imports: [BackLinkComponent, FormsModule, PageHeaderComponent, PersonPickerComponent],
  template: `
    <arsis-page-header eyebrow="Configurazioni" title="Ruoli nelle attività" description="Ruoli speciali che si assegnano nel registro presenze di ogni attività, come Maestro o Capobanda. Ogni ruolo può avere una maggiorazione del rimborso per chi lo ricopre.">
      <arsis-back-link class="back-link--compact" link="/settings" label="Configurazioni" />
    </arsis-page-header>

    <section class="card">
      <h2>{{ editing() ? 'Modifica “' + editing()!.name + '”' : 'Nuovo ruolo' }}</h2>
      <form (ngSubmit)="save()">
        <label>Nome<input name="name" [(ngModel)]="draft.name" maxlength="100" placeholder="Es. Maestro, Capobanda" required /></label>
        <label>Descrizione<input name="description" [(ngModel)]="draft.description" maxlength="500" /></label>
        <label>Maggiorazione del rimborso
          <select name="bonusType" [(ngModel)]="draft.bonus_type">
            <option value="none">Nessuna</option>
            <option value="percentage">Percentuale sulla quota di presenza</option>
            <option value="fixed">Importo fisso (€)</option>
          </select>
        </label>
        @if (draft.bonus_type !== 'none') {
          <label>{{ draft.bonus_type === 'percentage' ? 'Percentuale (%)' : 'Importo (€)' }}<input name="bonusValue" type="number" min="0.01" [max]="draft.bonus_type === 'percentage' ? 1000 : null" step="0.01" [(ngModel)]="draft.bonus_value" required /></label>
        } @else { <span></span> }
        <div class="default-person">
          <span>Persona predefinita <small>(facoltativa)</small></span>
          @if (draft.default_person; as person) {
            <span class="chosen"><strong>{{ person.name }}</strong><button type="button" class="button button--secondary" (click)="draft.default_person = null">Rimuovi</button></span>
          } @else {
            <arsis-person-picker placeholder="Cerca la persona che di solito ricopre il ruolo…" (picked)="pickDefault($event)" />
          }
          <small>Viene proposta nel registro presenze delle attività in cui il ruolo è ancora vuoto; si può cambiare prima di salvare.</small>
        </div>
        <div class="actions">
          @if (editing()) { <button type="button" class="button button--secondary" (click)="reset()">Annulla</button> }
          <button class="button button--primary" [disabled]="busy()">{{ editing() ? 'Salva' : 'Aggiungi' }}</button>
        </div>
      </form>
      <p class="hint">La percentuale si calcola sulla quota di presenza del tipo di attività (non su carburante e pedaggi); l’importo fisso si aggiunge al rimborso. La maggiorazione spetta solo se la persona è presente. Come per gli altri rimborsi, l’importo viene fissato quando si salvano presenze o ruoli: le modifiche alla regola valgono per le registrazioni successive.</p>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
    </section>

    <section class="card list">
      <h2>Ruoli attivi</h2>
      <ul>
        @for (item of active(); track item.id) {
          <li>
            <span class="name"><strong>{{ item.name }}</strong>@if (item.description) { <small>{{ item.description }}</small> }@if (item.default_person_name) { <small>Predefinito: {{ item.default_person_name }}</small> }</span>
            <span class="figures" [class.muted]="!item.bonus_type">{{ bonusText(item) }}</span>
            <span class="row-actions">
              <button type="button" class="button button--secondary" (click)="edit(item)">Modifica</button>
              <button type="button" class="button button--secondary" (click)="archive(item)">Archivia</button>
            </span>
          </li>
        } @empty {
          <li class="empty">Nessun ruolo. Aggiungi ad esempio Maestro, Capobanda o Presentatore.</li>
        }
      </ul>
      @if (archived().length) {
        <details>
          <summary>Ruoli archiviati ({{ archived().length }})</summary>
          <ul>@for (item of archived(); track item.id) { <li><span class="name">{{ item.name }}</span><span class="figures muted">{{ bonusText(item) }}</span></li> }</ul>
        </details>
      }
    </section>
  `,
  styles: `
    .card { padding: var(--sp-6); }
    .card + .card { margin-top: var(--sp-5); }
    h2 { margin-top: 0; }
    form { align-items: end; display: grid; gap: var(--sp-4); grid-template-columns: repeat(2, minmax(0, 1fr)); }
    label { display: grid; gap: var(--sp-2); }
    .default-person { display: grid; gap: var(--sp-2); grid-column: 1 / -1; }
    .default-person > small { color: var(--text-secondary); }
    .chosen { align-items: center; display: flex; gap: var(--sp-3); }
    .actions { display: flex; gap: var(--sp-2); grid-column: 1 / -1; justify-content: flex-end; }
    input, select { min-height: 38px; min-width: 0; padding: var(--sp-2); }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); margin: var(--sp-4) 0 0; }
    .error { color: var(--color-danger); }
    ul { list-style: none; margin: 0; padding: 0; }
    li { align-items: center; border-top: var(--border-thin) solid var(--border-subtle); display: grid; gap: var(--sp-3); grid-template-columns: minmax(0, 1.4fr) minmax(0, 0.8fr) auto; padding: var(--sp-3) 0; }
    li:first-child { border-top: 0; }
    .name { display: grid; gap: var(--sp-1); }
    small, .empty, .muted { color: var(--text-secondary); }
    .figures { font-variant-numeric: tabular-nums; font-weight: var(--weight-semi); }
    .figures.muted { font-weight: normal; }
    .row-actions { display: flex; gap: var(--sp-2); }
    details { margin-top: var(--sp-5); }
    summary { color: var(--text-secondary); cursor: pointer; }
    @media (max-width: 800px) { form, li { grid-template-columns: 1fr; } }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ActivityRolesPageComponent {
  private readonly api = inject(ActivityRolesService);
  private readonly roles = signal<ActivityRole[]>([]);

  protected readonly active = computed(() => this.roles().filter((role) => !role.archived_at));
  protected readonly archived = computed(() => this.roles().filter((role) => role.archived_at));
  protected readonly editing = signal<ActivityRole | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected draft = emptyDraft();

  constructor() {
    this.load();
  }

  protected bonusText(role: ActivityRole): string {
    return roleBonusLabel(role.bonus_type, role.bonus_value);
  }

  protected edit(role: ActivityRole): void {
    this.editing.set(role);
    this.error.set('');
    this.draft = {
      name: role.name,
      description: role.description ?? '',
      bonus_type: role.bonus_type ?? 'none',
      bonus_value: role.bonus_value ?? '',
      default_person: role.default_person_id !== null ? { id: role.default_person_id, name: role.default_person_name ?? `#${role.default_person_id}` } : null,
    };
  }

  protected pickDefault(person: Person): void {
    this.draft.default_person = { id: person.id, name: `${person.first_name} ${person.last_name}` };
  }

  protected reset(): void {
    this.editing.set(null);
    this.error.set('');
    this.draft = emptyDraft();
  }

  protected save(): void {
    const name = this.draft.name.trim();
    if (!name) return;
    const type = this.draft.bonus_type === 'none' ? null : this.draft.bonus_type;
    const value = Number(this.draft.bonus_value);
    if (type && (!(value > 0) || (type === 'percentage' && value > 1000))) {
      this.error.set(type === 'percentage' ? 'La percentuale deve essere tra 0 e 1000.' : 'L’importo deve essere maggiore di zero.');
      return;
    }
    const payload = {
      name,
      description: this.draft.description.trim() || null,
      bonus_type: type,
      bonus_value: type ? value.toFixed(2) : null,
      default_person_id: this.draft.default_person?.id ?? null,
    };
    const current = this.editing();
    const request = current ? this.api.update(current.id, { ...payload, version: current.version }) : this.api.create(payload);
    this.busy.set(true);
    request.subscribe({
      next: () => { this.busy.set(false); this.reset(); this.load(); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')); },
    });
  }

  protected archive(role: ActivityRole): void {
    if (!window.confirm(`Archiviare il ruolo “${role.name}”? Non si potrà più assegnare; le attività in cui è già assegnato lo mantengono con la maggiorazione registrata.`)) return;
    this.api.archive(role.id, role.version).subscribe({
      next: () => { if (this.editing()?.id === role.id) this.reset(); this.load(); },
      error: (err: unknown) => this.error.set(apiErrorMessage(err, 'Archiviazione non riuscita.')),
    });
  }

  private load(): void {
    this.api.list(true).subscribe({ next: (roles) => this.roles.set(roles) });
  }
}
