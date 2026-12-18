import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ActivityTypesService } from '../../core/activities/activity-types.service';
import { apiErrorMessage } from '../../core/api/api-error';
import { BackLinkComponent } from '../../shared/ui/back-link.component';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';
import { METRIC_OPTIONS, Milestone, MilestoneMetric, MilestonesService, formatMetric, metricLabel } from './milestones.service';

interface MilestoneDraft {
  name: string;
  metric: MilestoneMetric;
  /** Activity types counted; empty: every type. */
  types: string[];
  threshold: string;
  notes: string;
}

const emptyDraft = (): MilestoneDraft => ({ name: '', metric: 'attendance_count', types: [], threshold: '10', notes: '' });

/** Configurable milestones: what is counted and the threshold to reach. */
@Component({
  selector: 'arsis-milestones-config',
  imports: [BackLinkComponent, FormsModule, PageHeaderComponent],
  template: `
    <arsis-page-header eyebrow="Obiettivi" title="Configura obiettivi" description="Ogni obiettivo conta presenze o rimborsi già registrati, compreso lo storico.">
      <arsis-back-link class="back-link--compact" link="/goals" label="Traguardi" />
    </arsis-page-header>

    <section class="card">
      <h2>{{ editing() ? 'Modifica “' + editing()!.name + '”' : 'Nuovo obiettivo' }}</h2>
      <form (ngSubmit)="save()">
        <label class="wide">Nome<input name="name" [(ngModel)]="draft.name" maxlength="200" required placeholder="Es. 10 prove" /></label>
        <label>Cosa si conta
          <select name="metric" [(ngModel)]="draft.metric">
            @for (option of metrics; track option.value) { <option [value]="option.value">{{ option.label }}</option> }
          </select>
        </label>
        <label>Soglia{{ isMoney() ? ' (€)' : '' }}<input name="threshold" type="number" [min]="isMoney() ? 0.01 : 1" [step]="isMoney() ? 0.01 : 1" [(ngModel)]="draft.threshold" required /></label>
        @if (!isMoney()) {
          <fieldset class="full types">
            <legend>Tipologie di attività conteggiate</legend>
            @for (type of typeOptions(); track type.code) {
              <label class="check"><input type="checkbox" [name]="'type-' + type.code" [checked]="draft.types.includes(type.code)" (change)="toggleType(type.code, $any($event.target).checked)" /><i [style.background]="type.color"></i>{{ type.plural_name }}@if (type.archived_at) { <small>(archiviata)</small> }</label>
            }
            <small class="types-hint">{{ draft.types.length ? 'Si sommano le presenze alle tipologie selezionate.' : 'Nessuna selezionata: contano le presenze a tutte le attività.' }}</small>
          </fieldset>
        }
        <label class="full">Note<textarea name="notes" rows="2" [(ngModel)]="draft.notes"></textarea></label>
        <div class="actions">
          @if (editing()) { <button type="button" class="button button--secondary" (click)="reset()">Annulla</button> }
          <button class="button button--primary" [disabled]="busy()">{{ editing() ? 'Salva' : 'Aggiungi' }}</button>
        </div>
      </form>
      <p class="hint">Cambiare la soglia non modifica gli azzeramenti già fatti: ognuno ha sottratto la soglia in vigore in quel momento.</p>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
    </section>

    <section class="card list">
      <ul>
        @for (item of active(); track item.id) {
          <li>
            <span class="name"><strong>{{ item.name }}</strong><small>{{ label(item) }}</small></span>
            <span class="figures">{{ format(item) }}</span>
            <span class="row-actions">
              <button type="button" class="button button--secondary" (click)="edit(item)">Modifica</button>
              <button type="button" class="button button--secondary" (click)="archive(item)">Archivia</button>
            </span>
          </li>
        } @empty {
          <li class="empty">Nessun obiettivo. Aggiungine uno, ad esempio «10 prove» o «150 € di rimborsi».</li>
        }
      </ul>
      @if (archived().length) {
        <details>
          <summary>Obiettivi archiviati ({{ archived().length }})</summary>
          <ul>@for (item of archived(); track item.id) { <li><span class="name">{{ item.name }}<small>{{ label(item) }}</small></span><span class="figures">{{ format(item) }}</span></li> }</ul>
        </details>
      }
    </section>
  `,
  styles: `
    .card { padding: var(--sp-6); }
    .card + .card { margin-top: var(--sp-5); }
    h2 { margin-top: 0; }
    form { align-items: end; display: grid; gap: var(--sp-4); grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) minmax(0, 0.6fr); }
    label { display: grid; gap: var(--sp-2); }
    label.full, .actions, fieldset.full { grid-column: 1 / -1; }
    .types { border: 0; display: flex; flex-wrap: wrap; gap: var(--sp-2) var(--sp-5); margin: 0; padding: 0; }
    .types legend { margin-bottom: var(--sp-2); padding: 0; }
    .types label.check { align-items: center; display: flex; gap: var(--sp-2); }
    .types label.check input { min-height: auto; }
    .types i { border-radius: var(--radius-full); height: 10px; width: 10px; }
    .types-hint { flex-basis: 100%; }
    input, select, textarea { min-height: 38px; min-width: 0; padding: var(--sp-2); }
    .actions { display: flex; gap: var(--sp-2); justify-content: flex-end; }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); margin: var(--sp-4) 0 0; }
    .error { color: var(--color-danger); }
    ul { list-style: none; margin: 0; padding: 0; }
    li { align-items: center; border-top: var(--border-thin) solid var(--border-subtle); display: grid; gap: var(--sp-3); grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) auto; padding: var(--sp-3) 0; }
    li:first-child { border-top: 0; }
    .name { display: grid; gap: var(--sp-1); }
    small, .figures, .empty { color: var(--text-secondary); }
    .figures { font-variant-numeric: tabular-nums; }
    .row-actions { display: flex; gap: var(--sp-2); }
    details { margin-top: var(--sp-5); }
    summary { color: var(--text-secondary); cursor: pointer; }
    @media (max-width: 800px) { form, li { grid-template-columns: 1fr; } }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MilestonesConfigComponent {
  private readonly api = inject(MilestonesService);
  private readonly types = inject(ActivityTypesService);
  private readonly milestones = signal<Milestone[]>([]);

  protected readonly metrics = METRIC_OPTIONS;
  protected readonly active = computed(() => this.milestones().filter((m) => !m.archived_at));
  protected readonly archived = computed(() => this.milestones().filter((m) => m.archived_at));
  protected readonly editing = signal<Milestone | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected draft = emptyDraft();

  constructor() {
    this.load();
  }

  /** Active types, plus archived ones the edited milestone still counts. */
  protected typeOptions() {
    return [...this.types.active(), ...this.types.archived().filter((type) => this.draft.types.includes(type.code))];
  }

  protected toggleType(code: string, checked: boolean): void {
    const others = this.draft.types.filter((type) => type !== code);
    this.draft.types = checked ? [...others, code] : others;
  }

  protected isMoney(): boolean {
    return this.draft.metric === 'reimbursement_total';
  }

  protected label(item: Milestone): string {
    if (item.metric !== 'attendance_count') return metricLabel(item.metric);
    if (!item.activity_types.length) return 'Presenze a tutte le attività';
    return `Presenze a ${item.activity_types.map((code) => this.types.pluralLabel(code).toLocaleLowerCase('it')).join(', ')}`;
  }

  protected format(item: Milestone): string {
    return formatMetric(item.metric, item.threshold);
  }

  protected edit(item: Milestone): void {
    this.editing.set(item);
    this.error.set('');
    this.draft = { name: item.name, metric: item.metric, types: [...item.activity_types], threshold: String(Number(item.threshold)), notes: item.notes ?? '' };
  }

  protected reset(): void {
    this.editing.set(null);
    this.error.set('');
    this.draft = emptyDraft();
  }

  protected save(): void {
    const name = this.draft.name.trim();
    const threshold = Number(this.draft.threshold);
    if (!name) return;
    if (!(threshold > 0) || (!this.isMoney() && !Number.isInteger(threshold))) {
      this.error.set(this.isMoney() ? 'La soglia deve essere un importo positivo.' : 'La soglia deve essere un numero intero positivo.');
      return;
    }
    const payload = { name, metric: this.draft.metric, activity_types: this.isMoney() ? [] : this.draft.types, threshold: threshold.toFixed(2), notes: this.draft.notes.trim() || null };
    const current = this.editing();
    const request = current ? this.api.update(current.id, { ...payload, version: current.version }) : this.api.create(payload);
    this.busy.set(true);
    request.subscribe({
      next: () => { this.busy.set(false); this.reset(); this.load(); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')); },
    });
  }

  protected archive(item: Milestone): void {
    if (!window.confirm(`Archiviare l'obiettivo “${item.name}”? Non comparirà più tra i traguardi.`)) return;
    this.api.archive(item.id, item.version).subscribe({
      next: () => { if (this.editing()?.id === item.id) this.reset(); this.load(); },
      error: (err: unknown) => this.error.set(apiErrorMessage(err, 'Archiviazione non riuscita.')),
    });
  }

  private load(): void {
    this.api.list(true).subscribe({ next: (items) => this.milestones.set(items) });
  }
}
