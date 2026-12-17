import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { EMPTY, catchError, fromEvent, map, of, startWith, switchMap, timer } from 'rxjs';

export type DatabaseStatus = 'checking' | 'ready' | 'unavailable';

/**
 * Live database state from the backend readiness probe, refreshed every minute
 * while the tab is visible.
 *
 * Provide it in the component that shows the status, not in root: polling then
 * stops when that page is left, so an idle tab lets the hosted backend sleep.
 */
@Injectable()
export class DatabaseStatusService {
  private readonly http = inject(HttpClient);
  private readonly document = inject(DOCUMENT);

  readonly status = toSignal(
    fromEvent(this.document, 'visibilitychange').pipe(
      startWith(null),
      map(() => this.document.visibilityState === 'visible'),
      switchMap((visible) => (visible ? timer(0, 60_000) : EMPTY)),
      switchMap(() =>
        this.http.get('/health/ready').pipe(
          map((): DatabaseStatus => 'ready'),
          catchError(() => of<DatabaseStatus>('unavailable')),
        ),
      ),
    ),
    { initialValue: 'checking' as DatabaseStatus },
  );

  readonly label = (status: DatabaseStatus): string =>
    ({ checking: 'Verifica in corso…', ready: 'Connesso', unavailable: 'Non raggiungibile' })[status];
}
