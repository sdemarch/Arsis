import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, forkJoin, map, switchMap } from 'rxjs';

import { Page } from '../../core/api/api.types';

const API_URL = '/api/v1';

export interface Person {
  readonly id: number;
  readonly first_name: string;
  readonly last_name: string;
  readonly email: string | null;
  readonly phone: string | null;
  readonly updated_at: string;
  readonly archived_at: string | null;
}

export interface PersonDetail extends Person {
  readonly birth_date: string | null;
  readonly birth_place: string | null;
  readonly tax_code: string | null;
  readonly residence_address: string | null;
  readonly membership_number: string | null;
  readonly admission_date: string | null;
  readonly progressive_number: number | null;
  readonly family_id: number | null;
  readonly withdrawal_date: string | null;
  readonly notes: string | null;
  readonly version: number;
}

export interface PersonCreate {
  readonly first_name: string;
  readonly last_name: string;
  readonly birth_date?: string | null;
  readonly birth_place?: string | null;
  readonly residence_address?: string | null;
  readonly membership_number?: string | null;
  readonly admission_date?: string | null;
  readonly email?: string | null;
  readonly phone?: string | null;
  readonly notes?: string | null;
  readonly roles?: string[];
}

export interface PeopleImportResult {
  readonly processed_rows: number;
}

export interface PersonRole {
  readonly id: number;
  readonly person_id: number;
  readonly role_type: string;
  readonly start_date: string;
  readonly end_date: string | null;
  readonly status: string;
  readonly notes: string | null;
  readonly archived_at: string | null;
  readonly version: number;
}

export interface PersonUpdate {
  readonly version: number;
  readonly first_name?: string;
  readonly last_name?: string;
  readonly birth_date?: string | null;
  readonly birth_place?: string | null;
  readonly tax_code?: string | null;
  readonly residence_address?: string | null;
  readonly membership_number?: string | null;
  readonly admission_date?: string | null;
  readonly withdrawal_date?: string | null;
  readonly email?: string | null;
  readonly phone?: string | null;
  readonly notes?: string | null;
}

/** Another member of a person's family (a sibling). */
export interface FamilyMember {
  readonly id: number;
  readonly first_name: string;
  readonly last_name: string;
  readonly archived_at: string | null;
}

export interface PersonListItem extends Person {
  readonly roles: string[];
}

@Injectable({ providedIn: 'root' })
export class PeopleService {
  constructor(private readonly http: HttpClient) {}

  listPeople(query: string): Observable<Page<PersonListItem>> {
    let params = new HttpParams().set('page_size', '100').set('include_archived', 'true');
    if (query.trim()) params = params.set('q', query.trim());

    return this.http.get<Page<Person>>(`${API_URL}/people`, { params }).pipe(
      switchMap((page) =>
        forkJoin(
          page.items.map((person) =>
            this.http
              .get<PersonRole[]>(`${API_URL}/people/${person.id}/roles`)
              .pipe(map((roles) => ({ ...person, roles: roles.map((role) => role.role_type) }))),
          ),
        ).pipe(map((items) => ({ ...page, items }))),
      ),
    );
  }

  /** Active people matching a name, optionally only those holding a role: one request, for pickers. */
  searchPeople(query: string, role?: string): Observable<Person[]> {
    let params = new HttpParams().set('page_size', '20').set('q', query.trim());
    if (role) params = params.set('role', role);
    return this.http.get<Page<Person>>(`${API_URL}/people`, { params }).pipe(map((page) => page.items));
  }

  listFamily(personId: number): Observable<FamilyMember[]> {
    return this.http.get<FamilyMember[]>(`${API_URL}/people/${personId}/family`);
  }

  /** Puts the two people in the same family; returns the members besides personId. */
  linkFamily(personId: number, otherId: number): Observable<FamilyMember[]> {
    return this.http.post<FamilyMember[]>(`${API_URL}/people/${personId}/family`, { person_id: otherId });
  }

  leaveFamily(personId: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/people/${personId}/family`);
  }

  getPerson(personId: number): Observable<PersonDetail> {
    return this.http.get<PersonDetail>(`${API_URL}/people/${personId}`);
  }

  listRoles(personId: number): Observable<PersonRole[]> {
    return this.http.get<PersonRole[]>(`${API_URL}/people/${personId}/roles`);
  }

  createPerson(payload: PersonCreate): Observable<PersonDetail> {
    return this.http.post<PersonDetail>(`${API_URL}/people`, payload);
  }

  importPeople(file: File): Observable<PeopleImportResult> {
    const data = new FormData();
    data.append('file', file);
    return this.http.post<PeopleImportResult>(`${API_URL}/people/import`, data);
  }

  /** "Libro soci": everyone who holds or held the Socio role, with all fields, as a landscape PDF. */
  memberRegister(): Observable<Blob> {
    return this.http.get(`${API_URL}/people/register.pdf`, { responseType: 'blob' });
  }

  peopleImportTemplate(): Observable<Blob> {
    return this.http.get(`${API_URL}/people/import/template`, { responseType: 'blob' });
  }

  updatePerson(personId: number, payload: PersonUpdate): Observable<PersonDetail> {
    return this.http.patch<PersonDetail>(`${API_URL}/people/${personId}`, payload);
  }

  archivePerson(personId: number, version: number): Observable<PersonDetail> {
    return this.http.delete<PersonDetail>(`${API_URL}/people/${personId}`, {
      params: new HttpParams().set('version', version),
    });
  }

  createRole(personId: number, roleType: string, startDate: string): Observable<PersonRole> {
    return this.http.post<PersonRole>(`${API_URL}/people/${personId}/roles`, {
      role_type: roleType,
      start_date: startDate,
    });
  }

  archiveRole(roleId: number, version: number): Observable<PersonRole> {
    return this.http.delete<PersonRole>(`${API_URL}/people/roles/${roleId}`, {
      params: new HttpParams().set('version', version),
    });
  }
}
