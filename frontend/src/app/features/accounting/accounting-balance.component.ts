import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ACCOUNT_LABELS, AccountingCategory, AccountingService, AccountingSummary, BalanceReportKind, apiErrorMessage } from './accounting.service';

interface CategoryRow {
  readonly name: string;
  readonly color: string | null;
  readonly amount: number;
}

/** Year balance: opening balances, closing balance per account and totals per category. */
@Component({
  selector: 'arsis-accounting-balance',
  imports: [DecimalPipe, FormsModule],
  template: `
    <section class="card exports">
      <div>
        <h2>Esporta in PDF</h2>
        <p>Il bilancio completo contiene conti, categorie, andamento mensile e tutti i movimenti dell’esercizio {{ year() }}; il riepilogo sta in una sola pagina.</p>
      </div>
      <div class="export-actions">
        <button type="button" class="button button--secondary" [disabled]="downloading() !== null" (click)="download('summary')">{{ downloading() === 'summary' ? 'Preparazione…' : 'Riepilogo (1 pagina)' }}</button>
        <button type="button" class="button button--primary" [disabled]="downloading() !== null" (click)="download('full')">{{ downloading() === 'full' ? 'Preparazione…' : 'Bilancio completo' }}</button>
      </div>
      @if (exportError()) { <p class="message error" role="alert">{{ exportError() }}</p> }
    </section>

    <section class="card opening">
      <h2>Saldi iniziali {{ year() }}</h2>
      <form (ngSubmit)="saveOpening()">
        <label>Banca (€)<input type="number" name="bank" step="0.01" [(ngModel)]="opening.bank" required /></label>
        <label>Cassa (€)<input type="number" name="cash" step="0.01" [(ngModel)]="opening.cash" required /></label>
        <button class="button button--primary" [disabled]="saving()">Salva saldi</button>
      </form>
      @if (message()) { <p class="message" [class.error]="failed()" role="status">{{ message() }}</p> }
    </section>

    <div class="table-shell">
      <table>
        <thead><tr><th>Conto</th><th class="num">Saldo iniziale</th><th class="num">Entrate</th><th class="num">Uscite</th><th class="num">Saldo finale</th></tr></thead>
        <tbody>
          @for (row of summary()?.accounts ?? []; track row.account) {
            <tr>
              <td>{{ accountLabels[row.account] }}</td>
              <td class="num">{{ +row.opening | number: '1.2-2' }} €</td>
              <td class="num in">{{ +row.income | number: '1.2-2' }} €</td>
              <td class="num out">{{ +row.expense | number: '1.2-2' }} €</td>
              <td class="num"><strong [class.out]="+row.closing < 0">{{ +row.closing | number: '1.2-2' }} €</strong></td>
            </tr>
          }
        </tbody>
        @if (total(); as t) {
          <tfoot><tr><th>Totale</th><th class="num">{{ t.opening | number: '1.2-2' }} €</th><th class="num">{{ t.income | number: '1.2-2' }} €</th><th class="num">{{ t.expense | number: '1.2-2' }} €</th><th class="num">{{ t.closing | number: '1.2-2' }} €</th></tr></tfoot>
        }
      </table>
    </div>

    <div class="categories">
      @for (group of groups(); track group.title) {
        <section class="card">
          <h2>{{ group.title }}</h2>
          <ul>
            @for (row of group.rows; track row.name) {
              <li><span><i [style.background]="row.color ?? 'var(--border-strong)'"></i>{{ row.name }}</span><span>{{ row.amount | number: '1.2-2' }} €</span></li>
            } @empty {
              <li class="empty">Nessun movimento.</li>
            }
          </ul>
        </section>
      }
    </div>
  `,
  styles: `
    :host { display: grid; gap: var(--sp-6); }
    .card { padding: var(--sp-5); }
    .exports { align-items: center; display: flex; flex-wrap: wrap; gap: var(--sp-4); justify-content: space-between; }
    .exports h2 { margin-bottom: var(--sp-1); }
    .exports p { color: var(--text-secondary); font-size: var(--text-sm); margin: 0; max-width: 60ch; }
    .exports .message { flex-basis: 100%; }
    .export-actions { display: flex; flex-wrap: wrap; gap: var(--sp-2); }
    h2 { font-size: var(--text-lg); margin: 0 0 var(--sp-4); }
    form { align-items: end; display: flex; flex-wrap: wrap; gap: var(--sp-4); }
    label { display: grid; gap: var(--sp-2); }
    input { min-height: 38px; }
    .message { margin: var(--sp-3) 0 0; color: var(--color-success); }
    .error, .out { color: var(--color-danger); }
    .in { color: var(--color-success); }
    table { width: 100%; }
    th, td { border-bottom: var(--border-thin) solid var(--border-subtle); padding: var(--sp-3); text-align: left; }
    .num { text-align: right; white-space: nowrap; }
    .categories { display: grid; gap: var(--sp-4); grid-template-columns: repeat(2, minmax(0, 1fr)); }
    ul { list-style: none; margin: 0; padding: 0; }
    li { border-top: var(--border-thin) solid var(--border-subtle); display: flex; justify-content: space-between; padding: var(--sp-2) 0; }
    li span:first-child { align-items: center; display: flex; gap: var(--sp-2); }
    i { border-radius: var(--radius-full); display: inline-block; height: 10px; width: 10px; }
    .empty { color: var(--text-secondary); }
    @media (max-width: 800px) { .categories { grid-template-columns: 1fr; } .table-shell { overflow-x: auto; } }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AccountingBalanceComponent {
  private readonly api = inject(AccountingService);

  readonly year = input.required<number>();
  readonly summary = input.required<AccountingSummary | null>();
  readonly categories = input.required<AccountingCategory[]>();
  readonly openingSaved = output<void>();

  protected readonly accountLabels = ACCOUNT_LABELS;
  protected opening = { bank: 0, cash: 0 };
  protected readonly saving = signal(false);
  protected readonly message = signal('');
  protected readonly failed = signal(false);
  protected readonly downloading = signal<BalanceReportKind | null>(null);
  protected readonly exportError = signal('');

  protected readonly total = computed(() => {
    const accounts = this.summary()?.accounts ?? [];
    if (!accounts.length) return null;
    const sum = (key: 'opening' | 'income' | 'expense' | 'closing') => accounts.reduce((s, a) => s + Number(a[key]), 0);
    return { opening: sum('opening'), income: sum('income'), expense: sum('expense'), closing: sum('closing') };
  });

  protected readonly groups = computed(() => {
    const rows = (direction: 'income' | 'expense'): CategoryRow[] =>
      (this.summary()?.categories ?? [])
        .filter((c) => c.direction === direction)
        .map((c) => {
          const category = this.categories().find((x) => x.id === c.category_id);
          return { name: category?.name ?? `Categoria #${c.category_id}`, color: category?.color ?? null, amount: Number(c.amount) };
        })
        .sort((a, b) => b.amount - a.amount);
    return [
      { title: 'Entrate per categoria', rows: rows('income') },
      { title: 'Uscite per categoria', rows: rows('expense') },
    ];
  });

  constructor() {
    effect(() => {
      const accounts = this.summary()?.accounts ?? [];
      const opening = (account: string) => Number(accounts.find((a) => a.account === account)?.opening ?? 0);
      this.opening = { bank: opening('bank'), cash: opening('cash') };
    });
  }

  protected download(kind: BalanceReportKind): void {
    const year = this.year();
    this.downloading.set(kind);
    this.exportError.set('');
    this.api.balanceReport(year, kind).subscribe({
      next: (file) => {
        this.downloading.set(null);
        const url = URL.createObjectURL(file);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = kind === 'full' ? `bilancio-${year}.pdf` : `riepilogo-bilancio-${year}.pdf`;
        anchor.click();
        URL.revokeObjectURL(url);
      },
      error: (err: unknown) => {
        this.downloading.set(null);
        this.exportError.set(apiErrorMessage(err, 'Preparazione del PDF non riuscita.'));
      },
    });
  }

  protected saveOpening(): void {
    this.saving.set(true);
    this.api.saveOpeningBalances(this.year(), { bank: Number(this.opening.bank).toFixed(2), cash: Number(this.opening.cash).toFixed(2) }).subscribe({
      next: () => {
        this.saving.set(false);
        this.failed.set(false);
        this.message.set('Saldi iniziali salvati.');
        this.openingSaved.emit();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.failed.set(true);
        this.message.set(apiErrorMessage(err, 'Salvataggio dei saldi non riuscito.'));
      },
    });
  }
}
