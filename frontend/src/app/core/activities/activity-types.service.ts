import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

const API_URL = '/api/v1/activity-types';
/** Neutral colour for a code the catalogue does not know (yet). */
const FALLBACK_COLOR = '#5A6572';

/** A configurable activity type (Prova, Concerto, Processione…) with its calendar colour. */
export interface ActivityType {
  readonly id: number;
  readonly code: string;
  readonly name: string;
  readonly plural_name: string;
  /** `#RRGGBB`, chosen from the palette in core/config/course-colors.ts. */
  readonly color: string;
  readonly display_order: number;
  /** Non-archived activities of this type. */
  readonly activity_count: number;
  readonly archived_at: string | null;
  readonly version: number;
}

export interface ActivityTypeWrite {
  readonly name?: string;
  readonly plural_name?: string;
  readonly color?: string;
  readonly display_order?: number;
}

/**
 * The activity type catalogue, loaded once and shared: labels, colours and options
 * everywhere come from here. Archived types are kept so past activities still read well.
 */
@Injectable({ providedIn: 'root' })
export class ActivityTypesService {
  private readonly http = inject(HttpClient);
  private readonly all = signal<ActivityType[]>([]);
  private requested = false;

  /** Types offered for new activities, in display order. */
  readonly active = computed(() => this.all().filter((type) => !type.archived_at));
  readonly archived = computed(() => this.all().filter((type) => type.archived_at));

  /** Starts loading on first use; later calls are no-ops unless `refresh()` is used. */
  ensureLoaded(): void {
    if (this.requested) return;
    this.requested = true;
    this.refresh().subscribe({ error: () => (this.requested = false) });
  }

  refresh(): Observable<ActivityType[]> {
    const params = new HttpParams().set('include_archived', true);
    return this.http.get<ActivityType[]>(API_URL, { params }).pipe(tap((types) => this.all.set(types)));
  }

  /** Types to offer in a form: the active ones, plus `current` if it has been archived meanwhile. */
  options(current?: string | null): ActivityType[] {
    this.ensureLoaded();
    const active = this.active();
    const kept = current ? this.all().find((type) => type.code === current && type.archived_at) : undefined;
    return kept ? [...active, kept] : active;
  }

  label(code: string): string {
    return this.find(code)?.name ?? code;
  }

  pluralLabel(code: string): string {
    return this.find(code)?.plural_name ?? code;
  }

  color(code: string): string {
    return this.find(code)?.color ?? FALLBACK_COLOR;
  }

  create(payload: ActivityTypeWrite): Observable<ActivityType> {
    return this.http.post<ActivityType>(API_URL, payload).pipe(tap(() => this.reload()));
  }

  update(id: number, payload: ActivityTypeWrite & { version: number }): Observable<ActivityType> {
    return this.http.patch<ActivityType>(`${API_URL}/${id}`, payload).pipe(tap(() => this.reload()));
  }

  archive(id: number, version: number): Observable<ActivityType> {
    const params = new HttpParams().set('version', version);
    return this.http.delete<ActivityType>(`${API_URL}/${id}`, { params }).pipe(tap(() => this.reload()));
  }

  private reload(): void {
    this.refresh().subscribe({ error: () => undefined });
  }

  private find(code: string): ActivityType | undefined {
    this.ensureLoaded();
    return this.all().find((type) => type.code === code);
  }
}

/** Soft background for a type colour, readable in both light and dark theme. */
export function typeTint(color: string, percent = 16): string {
  return `color-mix(in srgb, ${color} ${percent}%, transparent)`;
}
