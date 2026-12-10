import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { catchError, forkJoin, of } from 'rxjs';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { ApiError } from '../../core/api/api.types';
import { RoleTypesService } from '../../core/roles/role-types.service';
import { DetailCardComponent } from '../../shared/ui/detail-card.component';
import { ActivitiesService, Participation } from '../activities/activities.service';
import { FamilyMember, PeopleService, Person, PersonDetail, PersonRole, PersonUpdate } from './people.service';

@Component({
  selector: 'arsis-person-detail',
  imports: [DetailCardComponent, FormsModule, RouterLink],
  template: `
    @if (person(); as item) {
      <arsis-detail-card
        backLink="/people"
        backLabel="Tutte le persone"
        eyebrow="Persona"
        [title]="item.first_name + ' ' + item.last_name"
        [subtitle]="roleNames().join(' · ')"
        [editing]="editing()"
        [editable]="!item.archived_at"
        (editRequested)="editing() ? save() : beginEditing()"
      >
        <span detail-visual class="avatar avatar--large av-blue">{{ initials() }}</span>
        @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
        <div class="detail-sections">
          <section>
            <header>
              <div><p class="section-kicker">Anagrafica</p><h2>Dati personali</h2></div>
              <span class="status-badge" [class.status-badge--success]="!item.archived_at">{{ item.archived_at ? 'Archiviata' : 'Attiva' }}</span>
            </header>
            <div class="field-grid">
              <label><span>Nome</span>@if (editing()) { <input name="firstName" [(ngModel)]="draft.first_name" required /> } @else { <strong>{{ item.first_name }}</strong> }</label>
              <label><span>Cognome</span>@if (editing()) { <input name="lastName" [(ngModel)]="draft.last_name" required /> } @else { <strong>{{ item.last_name }}</strong> }</label>
              <label><span>Data di nascita</span>@if (editing()) { <input name="birthDate" type="date" [(ngModel)]="draft.birth_date" /> } @else { <strong>{{ formatDate(item.birth_date) || 'Non indicata' }}</strong> }</label>
              <label><span>Luogo di nascita</span>@if (editing()) { <input name="birthPlace" [(ngModel)]="draft.birth_place" /> } @else { <strong>{{ item.birth_place || 'Non indicato' }}</strong> }</label>
              <label><span>Codice fiscale</span>@if (editing()) { <input name="taxCode" [(ngModel)]="draft.tax_code" /> } @else { <strong>{{ item.tax_code || 'Non indicato' }}</strong> }</label>
              <label class="field-grid__wide"><span>Indirizzo</span>@if (editing()) { <input name="address" [(ngModel)]="draft.residence_address" /> } @else { <strong>{{ item.residence_address || 'Non indicato' }}</strong> }</label>
            </div>
          </section>

          <section>
            <header><div><p class="section-kicker">Libro soci</p><h2>Tesseramento</h2></div></header>
            <div class="field-grid">
              <label><span>Numero progressivo</span><strong>{{ item.progressive_number ?? 'Non assegnato' }}</strong></label>
              <label><span>Numero tessera</span>@if (editing()) { <input name="membershipNumber" [(ngModel)]="draft.membership_number" maxlength="50" /> } @else { <strong>{{ item.membership_number || 'Non indicato' }}</strong> }</label>
              <label><span>Data ammissione</span>@if (editing()) { <input name="admissionDate" type="date" [(ngModel)]="draft.admission_date" /> } @else { <strong>{{ formatDate(item.admission_date) || 'Non indicata' }}</strong> }</label>
              <label><span>Data recesso/esclusione</span>@if (editing()) { <input name="withdrawalDate" type="date" [(ngModel)]="draft.withdrawal_date" [min]="draft.admission_date" /> } @else { <strong>{{ formatDate(item.withdrawal_date) || 'Nessuna' }}</strong> }</label>
            </div>
          </section>

          <section>
            <header><div><p class="section-kicker">Famiglia</p><h2>Nucleo familiare</h2></div></header>
            <div class="role-list">
              @for (member of family(); track member.id) {
                <div><a [routerLink]="['/people', member.id]">{{ member.first_name }} {{ member.last_name }}</a><small>{{ member.archived_at ? 'Archiviata' : 'Fratello o sorella' }}</small></div>
              } @empty { <p class="empty-value">Nessun familiare collegato. I fratelli iscritti ai corsi ricevono l’agevolazione “fratelli”, se configurata.</p> }
            </div>
            @if (editing()) {
              <div class="role-add">
                <input name="familySearch" type="search" placeholder="Cerca per nome…" [(ngModel)]="familyQuery" (ngModelChange)="searchFamily($event)" />
                <select name="familyCandidate" [(ngModel)]="familyCandidate"><option [ngValue]="null">{{ familyResults().length ? 'Scegli la persona…' : 'Cerca una persona' }}</option>@for (candidate of familyResults(); track candidate.id) { <option [ngValue]="candidate.id">{{ candidate.last_name }} {{ candidate.first_name }}</option> }</select>
                <button type="button" class="button button--secondary" [disabled]="!familyCandidate || saving()" (click)="linkFamily()">Collega</button>
              </div>
              @if (family().length) { <button type="button" class="text-button" (click)="leaveFamily()">Togli {{ item.first_name }} dal nucleo familiare</button> }
            }
          </section>

          <section>
            <header><div><p class="section-kicker">Ruoli</p><h2>Incarichi e appartenenze</h2></div></header>
            <div class="role-list">
              @for (role of roles(); track role.id) {
                <div><span>{{ roleLabel(role.role_type) }}</span><small>Dal {{ role.start_date }} · {{ role.status }}</small>@if (!item.archived_at) { <button type="button" class="text-button" (click)="archiveRole(role)">Rimuovi</button> }</div>
              } @empty { <p class="empty-value">Nessun ruolo assegnato.</p> }
            </div>
            @if (editing()) {
              <div class="role-add">
                <select name="newRole" [(ngModel)]="newRole"><option value="">Aggiungi un ruolo…</option>@for (role of roleOptions(); track role.value) { <option [value]="role.value">{{ role.label }}</option> }</select>
                <input name="roleStart" type="date" [(ngModel)]="roleStartDate" />
                <button type="button" class="button button--secondary" [disabled]="!newRole || saving()" (click)="addRole()">Aggiungi</button>
              </div>
            }
          </section>

          <section>
            <header><div><p class="section-kicker">Recapiti</p><h2>Contatti</h2></div></header>
            <div class="field-grid">
              <label><span>Email</span>@if (editing()) { <input name="email" type="email" [(ngModel)]="draft.email" /> } @else { <strong>{{ item.email || 'Non indicata' }}</strong> }</label>
              <label><span>Telefono</span>@if (editing()) { <input name="phone" type="tel" [(ngModel)]="draft.phone" /> } @else { <strong>{{ item.phone || 'Non indicato' }}</strong> }</label>
            </div>
          </section>

          <section>
            <header><div><p class="section-kicker">Informazioni interne</p><h2>Note</h2></div></header>
            @if (editing()) { <textarea name="notes" [(ngModel)]="draft.notes" rows="4"></textarea> } @else { <p class="empty-value">{{ item.notes || 'Nessuna nota inserita.' }}</p> }
          </section>

          <section>
            <header><div><p class="section-kicker">Rimborsi</p><h2>Totale maturato</h2></div></header>
            <p class="refund-total">{{ currency(refunds().total) }}</p>
            @if (refunds().total > 0) {
              <dl class="refund-breakdown">
                <div><dt>Presenze <small>{{ refunds().attended }}</small></dt><dd>{{ currency(refunds().flat) }}</dd></div>
                @if (refunds().trips) {
                  <div><dt>Chilometri <small>{{ refunds().trips }} {{ refunds().trips === 1 ? 'viaggio' : 'viaggi' }} da autista · {{ refunds().km }} km</small></dt><dd>{{ currency(refunds().mileage) }}</dd></div>
                  <div><dt>Pedaggi</dt><dd>{{ currency(refunds().highway) }}</dd></div>
                }
                <div class="refund-sum"><dt>Totale</dt><dd>{{ currency(refunds().total) }}</dd></div>
              </dl>
            }
            <p class="empty-value">Importi registrati con le presenze, secondo le regole in vigore in quel momento. Non crea movimenti in contabilità.</p>
          </section>

          @if (!item.archived_at) {
            <section class="danger-zone"><header><div><p class="section-kicker">Archiviazione</p><h2>Rimuovi dalla vista attiva</h2></div></header><p>La persona resta nello storico e può essere consultata.</p><button type="button" class="button button--secondary" (click)="archivePerson()">Archivia persona</button></section>
          }
        </div>
      </arsis-detail-card>
    } @else { <p class="empty-value">Caricamento della persona…</p> }
  `,
  styles: `
    .error { color: var(--color-danger); margin: 0 0 var(--sp-4); }
    input, select, textarea { border: var(--border-thin) solid var(--border-default); border-radius: var(--radius-md); font: inherit; padding: var(--sp-2); width: 100%; }
    .role-list { display: grid; gap: var(--sp-2); } .role-list > div { align-items: center; background: var(--bg-raised); border-radius: var(--radius-md); display: flex; gap: var(--sp-3); padding: var(--sp-3); }
    .role-list small { color: var(--text-secondary); flex: 1; } .text-button { background: transparent; border: 0; color: var(--color-danger); cursor: pointer; }
    .role-add { display: grid; gap: var(--sp-3); grid-template-columns: 1fr 160px auto; margin-top: var(--sp-4); } .role-add .button { white-space: nowrap; }
    .refund-total { color: var(--color-success); font-family: var(--font-display); font-size: var(--text-2xl); margin: 0; }
    .refund-breakdown { display: grid; gap: var(--sp-2); margin: var(--sp-3) 0; max-width: 440px; }
    .refund-breakdown div { align-items: baseline; display: flex; gap: var(--sp-3); justify-content: space-between; }
    .refund-breakdown dt small { color: var(--text-secondary); font-size: var(--text-sm); margin-left: var(--sp-2); }
    .refund-breakdown dd { font-variant-numeric: tabular-nums; margin: 0; }
    .refund-sum { border-top: var(--border-thin) solid var(--border-subtle); font-weight: var(--weight-semi); padding-top: var(--sp-2); }
    .danger-zone { border: var(--border-thin) solid color-mix(in srgb, var(--color-danger) 35%, var(--border-default)); border-radius: var(--radius-md); padding: var(--sp-5); } .danger-zone p { color: var(--text-secondary); }
    @media (max-width: 640px) { .role-add { grid-template-columns: 1fr; } .role-list > div { align-items: flex-start; flex-direction: column; } }
  `,
  styleUrl: '../../shared/ui/detail-fields.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PersonDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly peopleService = inject(PeopleService);
  private readonly personId = Number(this.route.snapshot.paramMap.get('personId'));
  protected readonly person = signal<PersonDetail | null>(null);
  protected readonly roles = signal<PersonRole[]>([]);
  protected readonly family = signal<FamilyMember[]>([]);
  protected readonly familyResults = signal<Person[]>([]);
  protected familyQuery = '';
  protected familyCandidate: number | null = null;
  protected readonly participations = toSignal(inject(ActivitiesService).participations(this.personId).pipe(catchError(() => of<Participation[]>([]))), { initialValue: [] });
  /** How the person's reimbursement total is made up. */
  protected readonly refunds = computed(() => {
    const present = this.participations().filter((p) => p.attendance === 'present');
    const trips = present.filter((p) => p.distance_km !== null);
    const sum = (pick: (p: Participation) => string | number | null) => present.reduce((total, p) => total + Number(pick(p) ?? 0), 0);
    return {
      attended: present.length,
      flat: sum((p) => p.reimbursement_flat),
      trips: trips.length,
      km: sum((p) => p.distance_km),
      mileage: sum((p) => p.reimbursement_mileage),
      highway: sum((p) => p.reimbursement_highway),
      total: sum((p) => p.reimbursement_amount),
    };
  });
  protected readonly editing = signal(false);
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  private readonly roleTypes = inject(RoleTypesService);
  /** Assignable roles the person does not hold right now. */
  protected readonly roleOptions = computed(() => {
    const held = new Set(this.roles().filter((role) => role.status === 'active' && !role.end_date).map((role) => role.role_type));
    return this.roleTypes.active().filter((role) => !held.has(role.code)).map((role) => ({ value: role.code, label: role.name }));
  });
  protected readonly roleNames = computed(() => this.roles().map((role) => this.roleLabel(role.role_type)));
  protected readonly initials = computed(() => {
    const person = this.person();
    return person ? `${person.first_name[0] ?? ''}${person.last_name[0] ?? ''}` : '';
  });
  protected draft = this.emptyDraft();
  protected newRole = '';
  protected roleStartDate = new Date().toISOString().slice(0, 10);

  constructor() { this.load(); }

  /** ISO date (YYYY-MM-DD) shown as DD/MM/YYYY; other values are shown as stored. */
  protected formatDate(value: string | null): string {
    const match = value?.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    return match ? `${match[3]}/${match[2]}/${match[1]}` : (value ?? '');
  }

  protected currency(value: string | number): string { return new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value)); }

  protected beginEditing(): void {
    const person = this.person();
    if (!person) return;
    this.draft = this.toDraft(person);
    this.editing.set(true);
    this.error.set(null);
  }

  protected save(): void {
    const person = this.person();
    if (!person || !this.draft.first_name.trim() || !this.draft.last_name.trim()) return;
    this.saving.set(true);
    this.error.set(null);
    const payload: PersonUpdate = {
      version: person.version,
      first_name: this.draft.first_name.trim(), last_name: this.draft.last_name.trim(),
      birth_date: this.emptyToNull(this.draft.birth_date), birth_place: this.emptyToNull(this.draft.birth_place),
      tax_code: this.emptyToNull(this.draft.tax_code), residence_address: this.emptyToNull(this.draft.residence_address),
      membership_number: this.emptyToNull(this.draft.membership_number), admission_date: this.emptyToNull(this.draft.admission_date),
      withdrawal_date: this.emptyToNull(this.draft.withdrawal_date),
      email: this.emptyToNull(this.draft.email), phone: this.emptyToNull(this.draft.phone), notes: this.emptyToNull(this.draft.notes),
    };
    this.peopleService.updatePerson(person.id, payload).subscribe({ next: () => { this.editing.set(false); this.finishAndReload(); }, error: (response) => this.fail(response) });
  }

  protected addRole(): void {
    const person = this.person();
    if (!person || !this.newRole) return;
    this.saving.set(true); this.error.set(null);
    this.peopleService.createRole(person.id, this.newRole, this.roleStartDate).subscribe({ next: () => { this.newRole = ''; this.finishAndReload(); }, error: (response) => this.fail(response) });
  }

  protected archiveRole(role: PersonRole): void {
    if (!window.confirm(`Rimuovere il ruolo ${this.roleLabel(role.role_type)}?`)) return;
    this.saving.set(true); this.error.set(null);
    this.peopleService.archiveRole(role.id, role.version).subscribe({ next: () => this.finishAndReload(), error: (response) => this.fail(response) });
  }

  protected archivePerson(): void {
    const person = this.person();
    if (!person || !window.confirm(`Archiviare ${person.first_name} ${person.last_name}?`)) return;
    this.saving.set(true); this.error.set(null);
    this.peopleService.archivePerson(person.id, person.version).subscribe({ next: () => this.finishAndReload(), error: (response) => this.fail(response) });
  }

  protected roleLabel(type: string): string { return this.roleTypes.label(type); }

  protected searchFamily(query: string): void {
    this.familyCandidate = null;
    if (query.trim().length < 2) { this.familyResults.set([]); return; }
    const excluded = new Set([this.personId, ...this.family().map((member) => member.id)]);
    this.peopleService.searchPeople(query).subscribe({ next: (people) => this.familyResults.set(people.filter((person) => !person.archived_at && !excluded.has(person.id))) });
  }

  protected linkFamily(): void {
    if (!this.familyCandidate) return;
    this.saving.set(true); this.error.set(null);
    this.peopleService.linkFamily(this.personId, this.familyCandidate).subscribe({
      next: (members) => { this.family.set(members); this.familyQuery = ''; this.familyCandidate = null; this.familyResults.set([]); this.saving.set(false); },
      error: (response) => this.fail(response),
    });
  }

  protected leaveFamily(): void {
    const person = this.person();
    if (!person || !window.confirm(`Togliere ${person.first_name} dal nucleo familiare? Le agevolazioni per i fratelli verranno ricalcolate.`)) return;
    this.saving.set(true); this.error.set(null);
    this.peopleService.leaveFamily(this.personId).subscribe({ next: () => this.finishAndReload(), error: (response) => this.fail(response) });
  }

  private load(): void {
    forkJoin({ person: this.peopleService.getPerson(this.personId), roles: this.peopleService.listRoles(this.personId), family: this.peopleService.listFamily(this.personId) }).subscribe({
      next: ({ person, roles, family }) => { this.person.set(person); this.roles.set(roles); this.family.set(family); this.draft = this.toDraft(person); this.saving.set(false); },
      error: (response) => this.fail(response),
    });
  }

  private finishAndReload(): void { this.load(); }
  private fail(response: { error?: ApiError }): void { this.error.set(response.error?.error.message ?? 'Operazione non riuscita.'); this.saving.set(false); }
  private emptyToNull(value: string): string | null { return value.trim() || null; }
  private emptyDraft() { return { first_name: '', last_name: '', birth_date: '', birth_place: '', tax_code: '', residence_address: '', membership_number: '', admission_date: '', withdrawal_date: '', email: '', phone: '', notes: '' }; }
  private toDraft(person: PersonDetail) { return { first_name: person.first_name, last_name: person.last_name, birth_date: person.birth_date ?? '', birth_place: person.birth_place ?? '', tax_code: person.tax_code ?? '', residence_address: person.residence_address ?? '', membership_number: person.membership_number ?? '', admission_date: person.admission_date ?? '', withdrawal_date: person.withdrawal_date ?? '', email: person.email ?? '', phone: person.phone ?? '', notes: person.notes ?? '' }; }
}
