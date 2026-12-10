import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { catchError, map, of } from 'rxjs';

import { apiErrorMessage } from '../../core/api/api-error';
import { Person } from '../people/people.service';
import { PersonPickerComponent } from '../people/person-picker.component';
import { Course, CoursesService } from './courses.service';
import { EnrollmentsService } from './enrollments.service';
import { BackLinkComponent } from '../../shared/ui/back-link.component';

@Component({
  selector: 'arsis-enrollment-create',
  imports: [BackLinkComponent, FormsModule, PersonPickerComponent],
  template: `
    <arsis-back-link link="/school/enrollments" label="Tutte le iscrizioni" />
    <article class="card">
      <h1>Nuova iscrizione</h1>
      <form (ngSubmit)="save()">
        <label>Corso
          <select name="course" [(ngModel)]="courseId" required>
            <option [ngValue]="null">Seleziona…</option>
            @for (c of courses(); track c.id) { <option [ngValue]="c.id">{{ c.name }}</option> }
          </select>
        </label>
        <div class="field">
          <span>Allievo</span>
          @if (student(); as chosen) {
            <div class="chosen"><strong>{{ chosen.last_name }} {{ chosen.first_name }}</strong><button type="button" class="button button--secondary" (click)="student.set(null)">Cambia</button></div>
          } @else {
            <arsis-person-picker role="student" placeholder="Cerca l’allievo per nome…" (picked)="student.set($event)" />
            <small>Sono proposte solo le persone con ruolo allievo attivo; il ruolo si assegna dalla scheda persona.</small>
          }
        </div>
        <label>Data iscrizione<input name="enrolled" type="date" [(ngModel)]="enrolledOn" required /></label>
        <label>Inizio corso<input name="starts" type="date" [(ngModel)]="startsOn" required /></label>
        <label>Note<textarea name="notes" [(ngModel)]="notes"></textarea></label>
        @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
        <button class="button button--primary" [disabled]="saving()">Crea iscrizione</button>
      </form>
    </article>
  `,
  styles: `
    :host { display: block; margin: auto; max-width: 720px; }
    .card { padding: var(--sp-8); }
    form { display: grid; gap: var(--sp-4); }
    label, .field { display: grid; gap: var(--sp-2); }
    .chosen { align-items: center; display: flex; gap: var(--sp-3); justify-content: space-between; }
    input, select, textarea { padding: var(--sp-2); }
    small { color: var(--text-secondary); }
    .error { color: var(--color-danger); margin: 0; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EnrollmentCreateComponent {
  private readonly service = inject(EnrollmentsService);
  private readonly router = inject(Router);

  protected readonly courses = toSignal(inject(CoursesService).list().pipe(map((page) => page.items.filter((c) => !c.archived_at)), catchError(() => of<Course[]>([]))), { initialValue: [] });
  protected readonly saving = signal(false);
  protected readonly error = signal('');

  // Opened from a course page as /school/enrollments/new?course=ID.
  protected courseId: number | null = Number(inject(ActivatedRoute).snapshot.queryParamMap.get('course')) || null;
  protected readonly student = signal<Person | null>(null);
  protected enrolledOn = new Date().toISOString().slice(0, 10);
  protected startsOn = this.enrolledOn;
  protected notes = '';

  protected save(): void {
    const studentId = this.student()?.id;
    if (!this.courseId || !studentId) {
      this.error.set('Seleziona corso e allievo.');
      return;
    }
    this.saving.set(true);
    this.service.create({ course_id: this.courseId, student_person_id: studentId, enrolled_on: this.enrolledOn, starts_on: this.startsOn, notes: this.notes || null }).subscribe({
      next: (item) => void this.router.navigate(['/school/enrollments', item.id]),
      error: (err: unknown) => {
        this.saving.set(false);
        this.error.set(apiErrorMessage(err, 'Creazione dell’iscrizione non riuscita.'));
      },
    });
  }
}
