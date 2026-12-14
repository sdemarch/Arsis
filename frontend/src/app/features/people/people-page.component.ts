import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, combineLatest, debounceTime, distinctUntilChanged, of, switchMap } from 'rxjs';

import { RoleTypesService } from '../../core/roles/role-types.service';
import { FilterDropdownComponent, FilterOption } from '../../shared/ui/filter-dropdown.component';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';
import { PeopleService } from './people.service';

@Component({
  selector: 'arsis-people-page',
  imports: [FilterDropdownComponent, FormsModule, PageHeaderComponent, RouterLink],
  template: `
    <arsis-page-header eyebrow="Soci" title="Persone" description="Anagrafica unica di soci, musicanti, allievi e insegnanti.">
      <div class="actions"><label class="button button--secondary">Importa Excel<input type="file" accept=".xlsx" (change)="importFile($event)" /></label><button class="button button--secondary" type="button" (click)="downloadTemplate()">Scarica modello</button><button class="button button--secondary" type="button" [disabled]="printing()" (click)="printRegister()">{{ printing() ? 'Preparazione…' : 'Stampa libro soci' }}</button><a class="button button--primary" routerLink="/people/new">＋ Nuova persona</a></div>
    </arsis-page-header>

    @if (importMessage()) { <p class="notice" role="status">{{ importMessage() }}</p> }

    <div class="summary-line">
      <span><strong>{{ summary().active }}</strong> persone attive</span>
      <span><strong>{{ summary().archived }}</strong> archiviate</span>
    </div>

    <div class="toolbar">
      <div class="toolbar__group">
        <input class="search-input" type="search" placeholder="Cerca nome, email o telefono…" aria-label="Cerca persone" [ngModel]="search()" (ngModelChange)="setSearch($event)" />
        <arsis-filter-dropdown label="Tutti i ruoli" [options]="roleOptions()"[selected]="selectedRoles()" [multiple]="true" (selectionChange)="setRoles($event)" />
        <arsis-filter-dropdown label="Tutti gli stati" [options]="statusOptions" [selected]="selectedStatuses()" (selectionChange)="setStatuses($event)" />
      </div>
      <button class="button button--secondary" type="button" [disabled]="!hasFilters()" (click)="clearFilters()">Azzera filtri</button>
    </div>

    <div class="table-shell">
      <table>
        <thead><tr><th>Persona</th><th>Contatti</th><th>Ruoli</th><th>Stato</th><th>Ultima modifica</th><th></th></tr></thead>
        <tbody>
          @for (person of filteredPeople(); track person.id) {
            <tr [routerLink]="['/people', person.id]" tabindex="0" aria-label="Apri la scheda di {{ person.name }}">
              <td><a class="person" [routerLink]="['/people', person.id]"><span class="avatar {{ person.avatar }}">{{ person.initials }}</span><strong>{{ person.name }}</strong></a></td>
              <td><div class="contacts"><span>{{ person.email }}</span><small>{{ person.phone }}</small></div></td>
              <td><div class="roles">@for (role of person.roles; track role) { <span>{{ roleLabel(role) }}</span> }</div></td>
              <td><span class="status-badge status-badge--success">{{ person.status }}</span></td>
              <td><time>{{ person.updated }}</time></td>
              <td><button class="row-menu" type="button" aria-label="Azioni per {{ person.name }}">•••</button></td>
            </tr>
          }
          @empty { <tr><td class="empty-state" colspan="6">Nessuna persona corrisponde ai filtri selezionati.</td></tr> }
        </tbody>
      </table>
      <footer class="table-footer"><span>Mostrate {{ filteredPeople().length }} di {{ people().length }} persone</span></footer>
    </div>
  `,
  styles: `
    .summary-line { color: var(--text-secondary); display: flex; font-size: var(--text-sm); gap: var(--sp-5); margin: calc(var(--sp-5) * -1) 0 var(--sp-6); }
    .actions { display: flex; flex-wrap: wrap; gap: var(--sp-2); } .actions label input { display: none; } .notice { color: var(--text-secondary); }
    .summary-line strong { color: var(--text-primary); }
    tbody tr { cursor: pointer; }
    .person { align-items: center; color: var(--text-primary); display: flex; gap: var(--sp-3); text-decoration: none; }
    .contacts { display: grid; }
    .contacts small { color: var(--text-tertiary); }
    .roles { display: flex; flex-wrap: wrap; gap: var(--sp-1); }
    .roles span { background: var(--bg-raised); border-radius: var(--radius-full); color: var(--text-secondary); font-size: var(--text-xs); padding: var(--sp-1) var(--sp-2); }
    td time { color: var(--text-secondary); font-size: var(--text-sm); }
    .row-menu { background: transparent; border: 0; color: var(--text-tertiary); cursor: pointer; }
    .toolbar .button:disabled { cursor: not-allowed; opacity: .5; }
    .empty-state { color: var(--text-tertiary); padding: var(--sp-8); text-align: center; }
    .table-footer { align-items: center; border-top: var(--border-thin) solid var(--border-subtle); color: var(--text-secondary); display: flex; font-size: var(--text-sm); justify-content: space-between; padding: var(--sp-3) var(--sp-4); }
    .table-footer div { display: flex; gap: var(--sp-1); }
    .table-footer button, .table-footer strong { align-items: center; background: transparent; border: 0; border-radius: var(--radius-sm); color: var(--text-secondary); display: flex; height: 28px; justify-content: center; width: 28px; }
    .table-footer strong { background: var(--color-accent-soft); color: var(--color-accent-hover); }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PeoplePageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly peopleService = inject(PeopleService);
  private readonly queryParams = toSignal(this.route.queryParamMap, { initialValue: this.route.snapshot.queryParamMap });

  protected readonly search = computed(() => this.queryParams().get('q')?.trim() ?? '');
  protected readonly selectedRoles = computed(() => this.queryParams().getAll('role'));
  protected readonly selectedStatuses = computed(() => this.queryParams().getAll('status'));
  private readonly refresh = signal(0);
  private readonly response = toSignal(
    combineLatest([toObservable(this.search), toObservable(this.refresh)]).pipe(
      debounceTime(200),
      distinctUntilChanged(),
      switchMap(([query]) => this.peopleService.listPeople(query).pipe(catchError(() => of(null)))),
    ),
    { initialValue: null },
  );
  protected readonly importMessage = signal<string | null>(null);
  protected readonly people = computed(() =>
    (this.response()?.items ?? []).map((person) => ({
      ...person,
      name: `${person.first_name} ${person.last_name}`,
      initials: `${person.first_name[0] ?? ''}${person.last_name[0] ?? ''}`,
      avatar: `av-${['green', 'blue', 'amber', 'rose', 'violet', 'teal'][person.id % 6]}`,
      status: person.archived_at ? 'Archiviata' : 'Attiva',
      updated: new Intl.DateTimeFormat('it-IT', { dateStyle: 'medium' }).format(new Date(person.updated_at)),
    })),
  );
  protected readonly summary = computed(() => ({
    active: this.people().filter((person) => !person.archived_at).length,
    archived: this.people().filter((person) => Boolean(person.archived_at)).length,
  }));
  private readonly roles = inject(RoleTypesService);
  protected readonly roleOptions = computed<readonly FilterOption[]>(() =>
    this.roles.active().map((role) => ({ label: role.name, value: role.code })),
  );
  protected readonly statusOptions: readonly FilterOption[] = [
    { label: 'Attive', value: 'active' },
    { label: 'Archiviate', value: 'archived' },
  ];
  protected readonly hasFilters = computed(() => Boolean(this.search() || this.selectedRoles().length || this.selectedStatuses().length));
  protected readonly filteredPeople = computed(() => {
    const query = this.search().toLocaleLowerCase('it');
    const selectedRoleTypes = this.selectedRoles();
    const statuses = this.selectedStatuses();

    return this.people().filter((person) => {
      const matchesQuery = !query || [person.name, person.email ?? '', person.phone ?? ''].some((value) => value.toLocaleLowerCase('it').includes(query));
      const matchesRoles = !selectedRoleTypes.length || selectedRoleTypes.some((role) => person.roles.includes(role));
      const personStatus = person.status === 'Attiva' ? 'active' : 'archived';
      const matchesStatus = !statuses.length || statuses.includes(personStatus);
      return matchesQuery && matchesRoles && matchesStatus;
    });
  });

  protected setSearch(query: string): void {
    this.updateQuery({ q: query.trim() || null });
  }

  protected setRoles(roles: readonly string[]): void {
    this.updateQuery({ role: roles.length ? [...roles] : null });
  }

  protected setStatuses(statuses: readonly string[]): void {
    this.updateQuery({ status: statuses.length ? [...statuses] : null });
  }

  protected clearFilters(): void {
    this.updateQuery({ q: null, role: null, status: null });
  }

  protected readonly printing = signal(false);

  /** Downloads the "Libro soci" PDF (current and former soci, every field). */
  protected printRegister(): void {
    this.printing.set(true);
    this.importMessage.set(null);
    this.peopleService.memberRegister().subscribe({
      next: (file) => {
        this.printing.set(false);
        const url = URL.createObjectURL(file);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = 'libro-soci.pdf';
        anchor.click();
        URL.revokeObjectURL(url);
      },
      error: () => {
        this.printing.set(false);
        this.importMessage.set('Preparazione del libro soci non riuscita.');
      },
    });
  }

  protected downloadTemplate(): void {
    this.peopleService.peopleImportTemplate().subscribe({
      next: (file) => {
        const url = URL.createObjectURL(file);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = 'modello-anagrafiche.xlsx';
        anchor.click();
        URL.revokeObjectURL(url);
      },
      error: () => this.importMessage.set('Download del modello non riuscito.'),
    });
  }

  protected importFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    this.importMessage.set(null);
    this.peopleService.importPeople(file).subscribe({
      next: (result) => {
        this.importMessage.set(`${result.processed_rows} anagrafiche importate.`);
        input.value = '';
        this.refresh.update((value) => value + 1);
      },
      error: (response: { error?: { error?: { message?: string } } }) => {
        this.importMessage.set(response.error?.error?.message ?? 'Importazione non riuscita.');
        input.value = '';
      },
    });
  }

  protected roleLabel(role: string): string {
    return this.roles.label(role);
  }

  private updateQuery(queryParams: Record<string, string | string[] | null>): void {
    void this.router.navigate([], { relativeTo: this.route, queryParams, queryParamsHandling: 'merge', replaceUrl: true });
  }
}
