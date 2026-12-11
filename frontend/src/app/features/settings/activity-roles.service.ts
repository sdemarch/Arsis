import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

const API_URL = '/api/v1';

export type RoleBonusType = 'fixed' | 'percentage';

/** A special role of an activity (Maestro, Capobanda…) with its optional reimbursement bonus. */
export interface ActivityRole {
  readonly id: number;
  readonly name: string;
  readonly description: string | null;
  readonly bonus_type: RoleBonusType | null;
  readonly bonus_value: string | null;
  /** Person proposed in the attendance register when the role is empty. */
  readonly default_person_id: number | null;
  readonly default_person_name: string | null;
  readonly display_order: number;
  readonly archived_at: string | null;
  readonly version: number;
}

export interface ActivityRoleWrite {
  readonly name?: string;
  readonly description?: string | null;
  readonly bonus_type?: RoleBonusType | null;
  readonly bonus_value?: string | null;
  readonly default_person_id?: number | null;
  readonly version?: number;
}

@Injectable({ providedIn: 'root' })
export class ActivityRolesService {
  constructor(private readonly http: HttpClient) {}

  list(includeArchived = false): Observable<ActivityRole[]> {
    return this.http.get<ActivityRole[]>(`${API_URL}/activity-roles`, { params: new HttpParams().set('include_archived', includeArchived) });
  }

  create(payload: ActivityRoleWrite): Observable<ActivityRole> {
    return this.http.post<ActivityRole>(`${API_URL}/activity-roles`, payload);
  }

  update(id: number, payload: ActivityRoleWrite & { version: number }): Observable<ActivityRole> {
    return this.http.patch<ActivityRole>(`${API_URL}/activity-roles/${id}`, payload);
  }

  archive(id: number, version: number): Observable<ActivityRole> {
    return this.http.delete<ActivityRole>(`${API_URL}/activity-roles/${id}`, { params: new HttpParams().set('version', version) });
  }
}

/** Short Italian description of a role bonus, e.g. "+20% sulla presenza" or "+5,00 €". */
export function roleBonusLabel(type: RoleBonusType | null, value: string | null): string {
  if (type === null || value === null) return 'Nessuna maggiorazione';
  return type === 'percentage'
    ? `+${Number(value).toLocaleString('it-IT')}% sulla presenza`
    : `+${new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value))}`;
}
