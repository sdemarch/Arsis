import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { catchError, map, of } from 'rxjs';

import { apiErrorMessage } from '../../core/api/api-error';
import { BackLinkComponent } from '../../shared/ui/back-link.component';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';
import { Course, CoursesService } from '../school/courses.service';
import { DiscountCondition, DiscountRule, DiscountRulesService, DiscountType, discountLabel } from './discount-rules.service';

interface RuleDraft {
  name: string;
  condition_type: DiscountCondition;
  max_age: number | null;
  discount_type: DiscountType;
  value: string;
  course_id: number | null;
  notes: string;
}

const emptyDraft = (): RuleDraft => ({ name: '', condition_type: 'sibling', max_age: null, discount_type: 'percentage', value: '', course_id: null, notes: '' });

/** Configurable discounts on course fees: siblings and age, the best one applies. */
@Component({
  selector: 'arsis-discount-rules-page',
  imports: [BackLinkComponent, FormsModule, PageHeaderComponent],
  template: `
    <arsis-page-header eyebrow="Configurazioni" title="Agevolazioni" description="Sconti sulla tariffa annuale dei corsi. Se più regole valgono per la stessa iscrizione, si applica solo quella più conveniente.">
      <arsis-back-link class="back-link--compact" link="/settings" label="Configurazioni" />
    </arsis-page-header>

    <section class="card">
      <h2>{{ editing() ? 'Modifica “' + editing()!.name + '”' : 'Nuova regola' }}</h2>
      <form (ngSubmit)="save()">
        <label class="wide">Nome<input name="name" [(ngModel)]="draft.name" maxlength="200" placeholder="Es. Fratelli, Under 14" required /></label>
        <label>Condizione
          <select name="condition" [(ngModel)]="draft.condition_type">
            <option value="sibling">Ha un fratello o una sorella iscritti</option>
            <option value="age_under">Età inferiore a…</option>
          </select>
        </label>
        @if (draft.condition_type === 'age_under') {
          <label>Anni (età all’inizio dell’iscrizione)<input name="maxAge" type="number" min="1" max="120" step="1" [(ngModel)]="draft.max_age" required /></label>
        } @else { <span></span> }
        <label>Tipo di sconto
          <select name="discountType" [(ngModel)]="draft.discount_type">
            <option value="percentage">Percentuale</option>
            <option value="fixed">Importo fisso (€)</option>
          </select>
        </label>
        <label>{{ draft.discount_type === 'percentage' ? 'Percentuale (%)' : 'Importo (€)' }}<input name="value" type="number" min="0.01" [max]="draft.discount_type === 'percentage' ? 100 : null" step="0.01" [(ngModel)]="draft.value" required /></label>
        <label class="wide">Corsi
          <select name="course" [(ngModel)]="draft.course_id">
            <option [ngValue]="null">Tutti i corsi</option>
            @for (course of courses(); track course.id) { <option [ngValue]="course.id">Solo {{ course.name }}</option> }
          </select>
        </label>
        <label class="full">Note<textarea name="notes" rows="2" [(ngModel)]="draft.notes"></textarea></label>
        <div class="actions">
          @if (editing()) { <button type="button" class="button button--secondary" (click)="reset()">Annulla</button> }
          <button class="button button--primary" [disabled]="busy()">{{ editing() ? 'Salva' : 'Aggiungi' }}</button>
        </div>
      </form>
      <p class="hint">Le regole si applicano alle nuove iscrizioni e, per i fratelli, ogni volta che cambia il nucleo familiare o un’iscrizione. Dopo aver modificato una regola usa “Applica alle iscrizioni attive” per aggiornare quelle esistenti; le agevolazioni impostate a mano non vengono toccate.</p>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      @if (notice()) { <p class="notice" role="status">{{ notice() }}</p> }
    </section>

    <section class="card list">
      <header class="list-header"><h2>Regole attive</h2><button type="button" class="button button--secondary" [disabled]="busy() || !active().length" (click)="applyAll()">Applica alle iscrizioni attive</button></header>
      <ul>
        @for (item of active(); track item.id) {
          <li>
            <span class="name"><strong>{{ item.name }}</strong><small>{{ conditionText(item) }} · {{ courseText(item.course_id) }}</small></span>
            <span class="figures">{{ amountText(item) }}</span>
            <span class="row-actions">
              <button type="button" class="button button--secondary" (click)="edit(item)">Modifica</button>
              <button type="button" class="button button--secondary" (click)="archive(item)">Archivia</button>
            </span>
          </li>
        } @empty {
          <li class="empty">Nessuna regola. Aggiungi ad esempio uno sconto per i fratelli o per gli allievi più giovani.</li>
        }
      </ul>
      @if (archived().length) {
        <details>
          <summary>Regole archiviate ({{ archived().length }})</summary>
          <ul>@for (item of archived(); track item.id) { <li><span class="name">{{ item.name }}<small>{{ conditionText(item) }}</small></span><span class="figures">{{ amountText(item) }}</span></li> }</ul>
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
    label.wide, label.full, .actions { grid-column: 1 / -1; }
    input, select, textarea { min-height: 38px; min-width: 0; padding: var(--sp-2); }
    .actions { display: flex; gap: var(--sp-2); justify-content: flex-end; }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); margin: var(--sp-4) 0 0; }
    .error { color: var(--color-danger); }
    .notice { color: var(--color-success); }
    .list-header { align-items: center; display: flex; flex-wrap: wrap; gap: var(--sp-3); justify-content: space-between; margin-bottom: var(--sp-3); }
    .list-header h2 { margin: 0; }
    ul { list-style: none; margin: 0; padding: 0; }
    li { align-items: center; border-top: var(--border-thin) solid var(--border-subtle); display: grid; gap: var(--sp-3); grid-template-columns: minmax(0, 1.6fr) minmax(0, 0.6fr) auto; padding: var(--sp-3) 0; }
    li:first-child { border-top: 0; }
    .name { display: grid; gap: var(--sp-1); }
    small, .empty { color: var(--text-secondary); }
    .figures { font-variant-numeric: tabular-nums; font-weight: var(--weight-semi); }
    .row-actions { display: flex; gap: var(--sp-2); }
    details { margin-top: var(--sp-5); }
    summary { color: var(--text-secondary); cursor: pointer; }
    @media (max-width: 800px) { form, li { grid-template-columns: 1fr; } }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DiscountRulesPageComponent {
  private readonly api = inject(DiscountRulesService);
  private readonly rules = signal<DiscountRule[]>([]);
  private readonly allCourses = toSignal(inject(CoursesService).list().pipe(map((page) => page.items), catchError(() => of<Course[]>([]))), { initialValue: [] });

  protected readonly courses = computed(() => this.allCourses().filter((course) => !course.archived_at));
  protected readonly active = computed(() => this.rules().filter((rule) => !rule.archived_at));
  protected readonly archived = computed(() => this.rules().filter((rule) => rule.archived_at));
  protected readonly editing = signal<DiscountRule | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected draft = emptyDraft();

  constructor() {
    this.load();
  }

  protected conditionText(rule: DiscountRule): string {
    return rule.condition_type === 'sibling' ? 'Fratelli iscritti' : `Età inferiore a ${rule.max_age} anni`;
  }

  protected courseText(courseId: number | null): string {
    if (courseId === null) return 'tutti i corsi';
    return `solo ${this.allCourses().find((course) => course.id === courseId)?.name ?? `corso #${courseId}`}`;
  }

  protected amountText(rule: DiscountRule): string {
    return discountLabel(rule.discount_type, rule.value);
  }

  protected edit(rule: DiscountRule): void {
    this.editing.set(rule);
    this.error.set('');
    this.notice.set('');
    this.draft = { name: rule.name, condition_type: rule.condition_type, max_age: rule.max_age, discount_type: rule.discount_type, value: rule.value, course_id: rule.course_id, notes: rule.notes ?? '' };
  }

  protected reset(): void {
    this.editing.set(null);
    this.error.set('');
    this.draft = emptyDraft();
  }

  protected save(): void {
    const name = this.draft.name.trim();
    const value = Number(this.draft.value);
    if (!name) return;
    if (!(value > 0) || (this.draft.discount_type === 'percentage' && value > 100)) {
      this.error.set(this.draft.discount_type === 'percentage' ? 'La percentuale deve essere tra 0 e 100.' : 'L’importo deve essere maggiore di zero.');
      return;
    }
    const ageRule = this.draft.condition_type === 'age_under';
    if (ageRule && !(Number(this.draft.max_age) >= 1)) {
      this.error.set('Indica l’età massima.');
      return;
    }
    const payload = {
      name,
      condition_type: this.draft.condition_type,
      max_age: ageRule ? Number(this.draft.max_age) : null,
      discount_type: this.draft.discount_type,
      value: value.toFixed(2),
      course_id: this.draft.course_id,
      notes: this.draft.notes.trim() || null,
    };
    const current = this.editing();
    const request = current ? this.api.update(current.id, { ...payload, version: current.version }) : this.api.create(payload);
    this.busy.set(true);
    this.notice.set('');
    request.subscribe({
      next: () => { this.busy.set(false); this.reset(); this.load(); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')); },
    });
  }

  protected archive(rule: DiscountRule): void {
    if (!window.confirm(`Archiviare la regola “${rule.name}”? Le iscrizioni che già la usano mantengono lo sconto finché non applichi di nuovo le regole.`)) return;
    this.api.archive(rule.id, rule.version).subscribe({
      next: () => { if (this.editing()?.id === rule.id) this.reset(); this.load(); },
      error: (err: unknown) => this.error.set(apiErrorMessage(err, 'Archiviazione non riuscita.')),
    });
  }

  protected applyAll(): void {
    if (!window.confirm('Ricalcolare le agevolazioni di tutte le iscrizioni attive con le regole attuali? Quelle impostate a mano restano invariate.')) return;
    this.busy.set(true);
    this.error.set('');
    this.api.applyToActiveEnrollments().subscribe({
      next: ({ updated_enrollments }) => {
        this.busy.set(false);
        this.notice.set(updated_enrollments === 1 ? '1 iscrizione aggiornata.' : `${updated_enrollments} iscrizioni aggiornate.`);
      },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Ricalcolo non riuscito.')); },
    });
  }

  private load(): void {
    this.api.list(true).subscribe({ next: (rules) => this.rules.set(rules) });
  }
}
