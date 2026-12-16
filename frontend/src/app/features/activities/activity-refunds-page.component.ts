import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ActivityTypesService } from '../../core/activities/activity-types.service';
import { ActivitiesService, RefundSummaryRow } from './activities.service';

@Component({
  selector: 'arsis-activity-refunds-page',
  imports: [RouterLink],
  template: `
    <p class="note">Importi registrati con le presenze: quota per tipologia di attività (maggiorazioni dei ruoli speciali comprese) e rimborso chilometrico agli autisti. Il riepilogo è informativo e non genera movimenti nella prima nota.</p>
    <div class="table-shell card"><table><thead><tr><th>Socio</th>@for (column of columns(); track column.code) { <th><i [style.background]="column.color"></i>{{ column.label }}</th> }<th>Km guidati</th><th>Carburante</th><th>Pedaggi</th><th>Totale</th></tr></thead><tbody>
      @for (row of rows(); track row.person_id) { <tr><td><a [routerLink]="['/people', row.person_id]">{{ row.person_name }}</a></td>@for (column of columns(); track column.code) { <td>{{ currency(row.by_type[column.code] ?? '0') }}</td> }<td>{{ row.distance_km || '—' }}</td><td>{{ currency(row.mileage) }}</td><td>{{ currency(row.highway) }}</td><td><strong>{{ currency(row.total) }}</strong></td></tr> }
      @empty { <tr><td [attr.colspan]="columns().length + 5" class="empty">Nessun rimborso maturato: registra almeno una presenza.</td></tr> }
    </tbody></table></div>
  `,
  styles: `.note{color:var(--text-secondary);margin:0 0 var(--sp-4)}.table-shell{overflow-x:auto;padding:var(--sp-2)}table{border-collapse:collapse;width:100%}th,td{border-bottom:var(--border-thin) solid var(--border-subtle);padding:var(--sp-3);text-align:left}th{color:var(--text-secondary);font-size:var(--text-sm);white-space:nowrap}th i{border-radius:var(--radius-full);display:inline-block;height:8px;margin-right:var(--sp-1);width:8px}td:not(:first-child){text-align:right}.empty{color:var(--text-secondary);text-align:center!important}`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ActivityRefundsPageComponent {
  private readonly activities = inject(ActivitiesService);
  private readonly types = inject(ActivityTypesService);
  protected readonly rows = signal<RefundSummaryRow[]>([]);
  /** One column per active type, plus archived types that still have amounts. */
  protected readonly columns = computed(() => {
    const used = new Set(this.rows().flatMap((row) => Object.keys(row.by_type)));
    const known = [...this.types.active(), ...this.types.archived().filter((type) => used.has(type.code))];
    const unknown = [...used].filter((code) => !known.some((type) => type.code === code));
    return [
      ...known.map((type) => ({ code: type.code, label: type.plural_name, color: type.color })),
      ...unknown.map((code) => ({ code, label: this.types.pluralLabel(code), color: this.types.color(code) })),
    ];
  });
  constructor() {
    this.types.ensureLoaded();
    this.activities.refundSummary().subscribe({ next: (rows) => this.rows.set(rows) });
  }
  protected currency(value: string): string { return new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value)); }
}
