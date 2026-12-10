import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';

import { apiErrorMessage } from '../../core/api/api-error';
import { DetailCardComponent } from '../../shared/ui/detail-card.component';
import { discountLabel } from '../settings/discount-rules.service';
import { Enrollment, EnrollmentsService, ManualDiscount } from './enrollments.service';

@Component({
  selector: 'arsis-enrollment-detail',
  imports: [DetailCardComponent, FormsModule],
  template: `
    @if (enrollment(); as item) {
      <arsis-detail-card backLink="/school/enrollments" backLabel="Tutte le iscrizioni" eyebrow="Iscrizione" [title]="'Iscrizione #' + item.id" [subtitle]="'Allievo #' + item.student_person_id + ' · Corso #' + item.course_id" [editing]="editing()" [editable]="!item.archived_at" (editRequested)="editing() ? save() : beginEdit()">
        <div detail-visual class="course-visual">♫</div>
        <div class="detail-sections">
          <section>
            <header><div><p class="section-kicker">Periodo</p><h2>Dettagli iscrizione</h2></div><span class="status-badge" [class.status-badge--success]="item.status === 'active'">{{ item.status }}</span></header>
            <div class="field-grid">
              <label><span>Inizio</span>@if (editing()) { <input type="date" [(ngModel)]="draft.starts_on" /> } @else { <strong>{{ item.starts_on }}</strong> }</label>
              <label><span>Fine</span>@if (editing()) { <input type="date" [(ngModel)]="draft.ends_on" /> } @else { <strong>{{ item.ends_on || 'Non definita' }}</strong> }</label>
              <label><span>Stato</span>@if (editing()) { <select [(ngModel)]="draft.status"><option value="active">Attiva</option><option value="completed">Completata</option><option value="cancelled">Annullata</option></select> } @else { <strong>{{ item.status }}</strong> }</label>
            </div>
          </section>

          <section>
            <header><div><p class="section-kicker">Quota</p><h2>Tariffa e agevolazione</h2></div></header>
            <dl class="fee">
              <div><dt>Tariffa annua</dt><dd>{{ money(item.annual_fee) }}</dd></div>
              <div>
                <dt>Agevolazione
                  @if (item.discount; as discount) {
                    <small>{{ discount.manual ? 'Impostata a mano' : discount.rule_name }}@if (discount.manual && discount.reason) { · {{ discount.reason }} } · {{ label(discount.discount_type, discount.value) }}</small>
                  } @else { <small>Nessuna regola applicabile</small> }
                </dt>
                <dd>{{ item.discount ? '−' + money(item.discount.amount) : '—' }}</dd>
              </div>
              <div class="fee-total"><dt>Da pagare</dt><dd>{{ money(item.final_fee) }}</dd></div>
            </dl>
            @if (!item.archived_at) {
              @if (manualOpen()) {
                <form class="manual" (ngSubmit)="saveManual()">
                  <label>Tipo<select name="type" [(ngModel)]="manual.discount_type"><option value="percentage">Percentuale</option><option value="fixed">Importo fisso (€)</option></select></label>
                  <label>Valore<input name="value" type="number" min="0" step="0.01" [(ngModel)]="manual.value" required /></label>
                  <label class="wide">Motivazione<input name="reason" [(ngModel)]="manual.reason" maxlength="500" placeholder="Es. accordo specifico" /></label>
                  <div class="actions"><button type="button" class="button button--secondary" (click)="manualOpen.set(false)">Annulla</button><button class="button button--primary" [disabled]="busy()">Salva agevolazione</button></div>
                </form>
              } @else {
                <div class="actions">
                  @if (item.discount?.manual) { <button type="button" class="button button--secondary" [disabled]="busy()" (click)="clearManual()">Torna alle regole automatiche</button> }
                  <button type="button" class="button button--secondary" (click)="openManual()">Imposta a mano</button>
                </div>
              }
              <p class="hint">Le agevolazioni automatiche seguono le regole in Configurazioni › Agevolazioni; se ne valgono più di una si applica la più conveniente. Un’agevolazione impostata a mano (anche a zero) non viene modificata dalle regole.</p>
            }
            @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
          </section>

          <section>
            <header><div><p class="section-kicker">Note</p><h2>Informazioni</h2></div></header>
            @if (editing()) { <textarea [(ngModel)]="draft.notes" rows="4"></textarea> } @else { <p class="empty-value">{{ item.notes || 'Nessuna nota inserita.' }}</p> }
          </section>

          @if (!item.archived_at) {
            <section><button class="button button--secondary" type="button" (click)="archive()">Archivia iscrizione</button></section>
          }
        </div>
      </arsis-detail-card>
    } @else { <p>Caricamento iscrizione…</p> }
  `,
  styles: `
    .fee { display: grid; gap: var(--sp-2); margin: 0 0 var(--sp-4); max-width: 480px; }
    .fee div { align-items: baseline; display: flex; gap: var(--sp-3); justify-content: space-between; }
    .fee dt small { color: var(--text-secondary); display: block; font-size: var(--text-sm); }
    .fee dd { font-variant-numeric: tabular-nums; margin: 0; white-space: nowrap; }
    .fee-total { border-top: var(--border-thin) solid var(--border-subtle); font-weight: var(--weight-semi); padding-top: var(--sp-2); }
    .manual { display: grid; gap: var(--sp-3); grid-template-columns: repeat(2, minmax(0, 1fr)); max-width: 560px; }
    .manual label { display: grid; gap: var(--sp-2); }
    .manual .wide, .manual .actions { grid-column: 1 / -1; }
    .actions { display: flex; flex-wrap: wrap; gap: var(--sp-2); }
    .manual .actions { justify-content: flex-end; }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); }
    .error { color: var(--color-danger); }
  `,
  styleUrls: ['../../shared/ui/detail-fields.css', './course-detail.component.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EnrollmentDetailComponent {
  private readonly service = inject(EnrollmentsService);
  private readonly router = inject(Router);
  private readonly id = Number(inject(ActivatedRoute).snapshot.paramMap.get('enrollmentId'));
  protected readonly enrollment = signal<Enrollment | null>(null);
  protected readonly editing = signal(false);
  protected readonly manualOpen = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected draft: Partial<Enrollment> = {};
  protected manual: { discount_type: ManualDiscount['discount_type']; value: string; reason: string } = { discount_type: 'percentage', value: '', reason: '' };

  constructor() {
    this.load();
  }

  protected money(value: string | null): string {
    return value === null ? '—' : new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value));
  }

  protected label(type: 'fixed' | 'percentage', value: string): string {
    return discountLabel(type, value);
  }

  protected beginEdit(): void {
    this.draft = { ...this.enrollment()! };
    this.editing.set(true);
  }

  protected save(): void {
    const item = this.enrollment();
    if (!item) return;
    const { starts_on, ends_on, status, notes } = this.draft;
    this.service.update(item.id, { starts_on, ends_on: ends_on || null, status, notes, version: item.version }).subscribe({
      next: () => { this.editing.set(false); this.load(); },
      error: (err: unknown) => this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')),
    });
  }

  protected openManual(): void {
    const discount = this.enrollment()?.discount;
    this.manual = discount?.manual
      ? { discount_type: discount.discount_type, value: discount.value, reason: discount.reason ?? '' }
      : { discount_type: 'percentage', value: '', reason: '' };
    this.error.set('');
    this.manualOpen.set(true);
  }

  protected saveManual(): void {
    const item = this.enrollment();
    const value = Number(this.manual.value);
    if (!item || !(value >= 0)) return;
    if (this.manual.discount_type === 'percentage' && value > 100) {
      this.error.set('La percentuale non può superare 100.');
      return;
    }
    this.busy.set(true);
    this.service.setManualDiscount(item.id, { discount_type: this.manual.discount_type, value: value.toFixed(2), reason: this.manual.reason.trim() || null }).subscribe({
      next: (updated) => { this.enrollment.set(updated); this.manualOpen.set(false); this.busy.set(false); this.error.set(''); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Salvataggio non riuscito.')); },
    });
  }

  protected clearManual(): void {
    const item = this.enrollment();
    if (!item) return;
    this.busy.set(true);
    this.service.clearManualDiscount(item.id).subscribe({
      next: (updated) => { this.enrollment.set(updated); this.busy.set(false); this.error.set(''); },
      error: (err: unknown) => { this.busy.set(false); this.error.set(apiErrorMessage(err, 'Operazione non riuscita.')); },
    });
  }

  protected archive(): void {
    const item = this.enrollment();
    if (item && window.confirm('Archiviare questa iscrizione?')) {
      this.service.archive(item.id, item.version).subscribe({ next: () => void this.router.navigate(['/school/enrollments']) });
    }
  }

  private load(): void {
    this.service.get(this.id).subscribe({ next: (item) => this.enrollment.set(item) });
  }
}
