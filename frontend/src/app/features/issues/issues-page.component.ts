import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { apiErrorMessage } from '../../core/api/api-error';
import { PageHeaderComponent } from '../../shared/ui/page-header.component';
import { CreatedIssue, IssuesService } from './issues.service';

@Component({
  selector: 'arsis-issues-page',
  imports: [FormsModule, PageHeaderComponent],
  template: `
    <arsis-page-header eyebrow="Supporto" title="Segnalazioni" description="Apri una issue nel repository di Arsis direttamente dal gestionale." />

    <form class="issue-form card" (ngSubmit)="submit()">
      <label>
        <span>Titolo</span>
        <input name="title" [(ngModel)]="title" required maxlength="256" [disabled]="submitting()" placeholder="Descrivi brevemente il problema" />
      </label>
      <label>
        <span>Descrizione</span>
        <textarea name="body" [(ngModel)]="body" required maxlength="65536" rows="10" [disabled]="submitting()" placeholder="Cosa è successo? Quali passaggi permettono di riprodurlo?" ></textarea>
      </label>
      <p class="hint">L’issue verrà aperta con l’account GitHub configurato sul computer.</p>
      <footer>
        <button class="button button--primary" type="submit" [disabled]="submitting() || !title.trim() || !body.trim()">
          {{ submitting() ? 'Apertura in corso…' : 'Apri segnalazione' }}
        </button>
      </footer>
      @if (createdIssue()) {
        <p class="feedback feedback--success" role="status">Segnalazione #{{ createdIssue()!.number }} aperta. <a [href]="createdIssue()!.url" target="_blank" rel="noopener noreferrer">Apri su GitHub</a></p>
      }
      @if (errorMessage()) { <p class="feedback feedback--error" role="alert">{{ errorMessage() }}</p> }
    </form>
  `,
  styles: `
    .issue-form { display: grid; gap: var(--sp-5); max-width: 760px; padding: var(--sp-6); }
    label { display: grid; gap: var(--sp-2); font-weight: var(--weight-semi); }
    input, textarea { font: inherit; font-weight: var(--weight-regular); resize: vertical; }
    .hint { color: var(--text-secondary); font-size: var(--text-sm); margin: 0; }
    footer { display: flex; justify-content: flex-end; }
    .feedback { margin: 0; }
    .feedback--success { color: var(--color-success); }
    .feedback--error { color: var(--color-danger); }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IssuesPageComponent {
  protected title = '';
  protected body = '';
  protected readonly submitting = signal(false);
  protected readonly createdIssue = signal<CreatedIssue | null>(null);
  protected readonly errorMessage = signal('');
  private readonly issues = inject(IssuesService);

  protected submit(): void {
    const title = this.title.trim();
    const body = this.body.trim();
    if (!title || !body || this.submitting()) return;
    this.submitting.set(true);
    this.errorMessage.set('');
    this.createdIssue.set(null);
    this.issues.create({ title, body }).subscribe({
      next: (issue) => {
        this.createdIssue.set(issue);
        this.title = '';
        this.body = '';
        this.submitting.set(false);
      },
      error: (error: unknown) => {
        this.errorMessage.set(apiErrorMessage(error, 'Impossibile aprire la segnalazione.'));
        this.submitting.set(false);
      },
    });
  }
}
