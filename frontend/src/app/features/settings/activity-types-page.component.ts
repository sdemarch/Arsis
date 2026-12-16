import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { ActivityType, ActivityTypesService, typeTint } from '../../core/activities/activity-types.service';
import { apiErrorMessage } from '../../core/api/api-error';
import { COURSE_COLORS } from '../../core/config/course-colors';
import { BackLinkComponent } from '../../shared/ui/back-link.component';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';

interface TypeDraft {
  name: string;
  plural_name: string;
  color: string;
}

const emptyDraft = (): TypeDraft => ({ name: '', plural_name: '', color: COURSE_COLORS[0].value });

/** Activity types (Prova, Concerto, Processione…) with the colour used in the calendar. */
@Component({
  selector: 'arsis-activity-types-page',
  imports: [BackLinkComponent, FormsModule, PageHeaderComponent, RouterLink],
  template: `
    <arsis-page-header eyebrow="Configurazioni" title="Tipologie di attività" description="Le tipologie con cui si classificano le attività della banda, come Prova, Concerto o Processione. Il colore identifica la tipologia nel calendario.">
      <arsis-back-link class="back-link--compact" link="/settings" label="Configurazioni" />
    </arsis-page-header>

    <section class="card">
      <h2>{{ editing() ? 'Modifica “' + editing()!.name + '”' : 'Nuova tipologia' }}</h2>
      <form (ngSubmit)="save()">
        <label>Nome<input name="name" [(ngModel)]="draft.name" maxlength="100" placeholder="Es. Sfilata" required /></label>
        <label>Plurale<input name="plural" [(ngModel)]="draft.plural_name" maxlength="100" placeholder="Es. Sfilate" required /><small>Usato nei filtri, nel menu e nel riepilogo rimborsi.</small></label>
        <fieldset class="palette">
          <legend>Colore</legend>
          @for (c of colors; track c.value) {
            <label class="swatch" [style.background]="c.value" [class.selected]="draft.color === c.value" [title]="c.name">
              <input type="radio" name="color" [value]="c.value" [(ngModel)]="draft.color" [attr.aria-label]="c.name" />
            </label>
          }
          <span class="preview" [style.background]="tint(draft.color)" [style.border-color]="draft.color">{{ draft.name.trim() || 'Anteprima' }}</span>
        </fieldset>
        <div class="actions">
          @if (editing()) { <button type="button" class="button button--secondary" (click)="reset()">Annulla</button> }
          <button class="button button--primary" [disabled]="busy()">{{ editing() ? 'Salva' : 'Aggiungi' }}</button>
        </div>
      </form>
      <p class="hint">L’importo del rimborso per presenza e il rimborso chilometrico di ogni tipologia si impostano in <a routerLink="/settings/activity-refund-rules">Rimborsi attività</a>; una nuova tipologia parte da 0 €.</p>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
    </section>

    <section class="card list">
      <h2>Tipologie attive</h2>
      <ul>
        @for (item of types.active(); track item.id; let first = $first; let last = $last) {
          <li>
            <span class="name"><i [style.background]="item.color"></i><span><strong>{{ item.name }}</strong><small>{{ item.plural_name }} · {{ item.activity_count === 1 ? '1 attività' : item.activity_count + ' attività' }}</small></span></span>
            <span class="row-actions">
              <button type="button" class="button button--secondary icon" (click)="move(item, -1)" [disabled]="first || busy()" [attr.aria-label]="'Sposta su ' + item.name">↑</button>
              <button type="button" class="button button--secondary icon" (click)="move(item, 1)" [disabled]="last || busy()" [attr.aria-label]="'Sposta giù ' + item.name">↓</button>
              <button type="button" class="button button--secondary" (click)="edit(item)">Modifica</button>
              <button type="button" class="button button--secondary" (click)="archive(item)" [disabled]="types.active().length === 1">Archivia</button>
            </span>
          </li>
        }
      </ul>
      @if (types.archived().length) {
        <details>
          <summary>Tipologie archiviate ({{ types.archived().length }})</summary>
          <ul>@for (item of types.archived(); track item.id) { <li><span class="name"><i [style.background]="item.color"></i><span>{{ item.name }}<small>{{ item.activity_count === 1 ? '1 attività' : item.activity_count + ' attività' }}</small></span></span></li> }</ul>
        </details>
      }
    </section>
  `,
  styles: `
    .card { padding: var(--sp-6); }
    .card + .card { margin-top: var(--sp-5); }
    h2 { margin-top: 0; }
    form { align-items: start; display: grid; gap: var(--sp-4); grid-template-columns: repeat(2, minmax(0, 1fr)); }
    label { display: grid; gap: var(--sp-2); }
    input:not([type='radio']) { min-height: 38px; min-width: 0; padding: var(--sp-2); }
    .palette { align-items: center; border: 0; display: flex; flex-wrap: wrap; gap: var(--sp-2); grid-column: 1 / -1; margin: 0; padding: 0; }
    .palette legend { margin-bottom: var(--sp-2); padding: 0; }
    .swatch { border: 2px solid transparent; border-radius: var(--radius-full); cursor: pointer; display: block; height: 28px; position: relative; width: 28px; }
    .swatch.selected { box-shadow: 0 0 0 2px var(--bg-surface), 0 0 0 4px var(--text-primary); }
    .swatch input { cursor: pointer; inset: 0; margin: 0; opacity: 0; position: absolute; }
    .swatch:has(input:focus-visible) { outline: 2px solid var(--color-accent); outline-offset: 3px; }
    .preview { border-left: 3px solid; border-radius: var(--radius-sm); font-size: var(--text-sm); margin-left: var(--sp-3); max-width: 220px; overflow: hidden; padding: 2px var(--sp-2); text-overflow: ellipsis; white-space: nowrap; }
    .actions { display: flex; gap: var(--sp-2); grid-column: 1 / -1; justify-content: flex-end; }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); margin: var(--sp-4) 0 0; }
    .error { color: var(--color-danger); }
    small { color: var(--text-secondary); }
    ul { list-style: none; margin: 0; padding: 0; }
    li { align-items: center; border-top: var(--border-thin) solid var(--border-subtle); display: flex; gap: var(--sp-3); justify-content: space-between; padding: var(--sp-3) 0; }
    li:first-child { border-top: 0; }
    .name { align-items: center; display: flex; gap: var(--sp-3); min-width: 0; }
    .name > span { display: grid; gap: var(--sp-1); }
    .name i { border-radius: var(--radius-full); flex: none; height: 14px; width: 14px; }
    .row-actions { display: flex; flex-wrap: wrap; gap: var(--sp-2); justify-content: flex-end; }
    .icon { min-width: 38px; padding-inline: var(--sp-2); }
    details { margin-top: var(--sp-5); }
    summary { color: var(--text-secondary); cursor: pointer; }
    @media (max-width: 800px) { form { grid-template-columns: 1fr; } li { align-items: start; flex-direction: column; } }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ActivityTypesPageComponent {
  protected readonly types = inject(ActivityTypesService);
  protected readonly colors = COURSE_COLORS;
  protected readonly tint = typeTint;
  protected readonly editing = signal<ActivityType | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected draft = emptyDraft();
  /** Every colour already in use, so a new type starts from a free one when possible. */
  private readonly usedColors = computed(() => new Set(this.types.active().map((type) => type.color)));

  constructor() {
    this.types.refresh().subscribe({ next: () => this.reset(), error: () => undefined });
  }

  protected edit(type: ActivityType): void {
    this.editing.set(type);
    this.error.set('');
    this.draft = { name: type.name, plural_name: type.plural_name, color: type.color };
  }

  protected reset(): void {
    this.editing.set(null);
    this.error.set('');
    const free = COURSE_COLORS.find((color) => !this.usedColors().has(color.value));
    this.draft = { ...emptyDraft(), color: (free ?? COURSE_COLORS[0]).value };
  }

  protected save(): void {
    const name = this.draft.name.trim();
    const plural = this.draft.plural_name.trim();
    if (!name || !plural) {
      this.error.set('Nome e plurale sono obbligatori.');
      return;
    }
    const payload = { name, plural_name: plural, color: this.draft.color };
    const current = this.editing();
    const request = current ? this.types.update(current.id, { ...payload, version: current.version }) : this.types.create(payload);
    this.busy.set(true);
    request.subscribe({
      next: () => { this.busy.set(false); this.reset(); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')); },
    });
  }

  /** Swaps the display order with the neighbour above (-1) or below (+1). */
  protected move(type: ActivityType, delta: -1 | 1): void {
    const list = this.types.active();
    const index = list.findIndex((item) => item.id === type.id);
    const other = list[index + delta];
    if (!other) return;
    // Orders are distinct (new types go last, + 10), so swapping them swaps the rows.
    this.busy.set(true);
    this.types.update(type.id, { display_order: other.display_order, version: type.version }).subscribe({
      next: () => this.types.update(other.id, { display_order: type.display_order, version: other.version }).subscribe({
        next: () => this.busy.set(false),
        error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Riordino non riuscito.')); },
      }),
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Riordino non riuscito.')); },
    });
  }

  protected archive(type: ActivityType): void {
    const used = type.activity_count ? ` Le ${type.activity_count} attività già registrate la mantengono.` : '';
    if (!window.confirm(`Archiviare la tipologia “${type.name}”? Non si potrà più scegliere per nuove attività.${used}`)) return;
    this.types.archive(type.id, type.version).subscribe({
      next: () => { if (this.editing()?.id === type.id) this.reset(); },
      error: (err: unknown) => this.error.set(apiErrorMessage(err, 'Archiviazione non riuscita.')),
    });
  }
}
