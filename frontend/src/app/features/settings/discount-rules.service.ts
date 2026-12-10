import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

const API_URL = '/api/v1';

export type DiscountCondition = 'sibling' | 'age_under';
export type DiscountType = 'fixed' | 'percentage';

/** A configurable discount on the annual fee of a course enrollment. */
export interface DiscountRule {
  readonly id: number;
  readonly name: string;
  readonly condition_type: DiscountCondition;
  readonly max_age: number | null;
  readonly discount_type: DiscountType;
  readonly value: string;
  readonly course_id: number | null;
  readonly notes: string | null;
  readonly archived_at: string | null;
  readonly version: number;
}

export interface DiscountRuleWrite {
  readonly name?: string;
  readonly condition_type?: DiscountCondition;
  readonly max_age?: number | null;
  readonly discount_type?: DiscountType;
  readonly value?: string;
  readonly course_id?: number | null;
  readonly notes?: string | null;
  readonly version?: number;
}

@Injectable({ providedIn: 'root' })
export class DiscountRulesService {
  constructor(private readonly http: HttpClient) {}

  list(includeArchived = false): Observable<DiscountRule[]> {
    return this.http.get<DiscountRule[]>(`${API_URL}/discount-rules`, { params: new HttpParams().set('include_archived', includeArchived) });
  }

  create(payload: DiscountRuleWrite): Observable<DiscountRule> {
    return this.http.post<DiscountRule>(`${API_URL}/discount-rules`, payload);
  }

  update(id: number, payload: DiscountRuleWrite & { version: number }): Observable<DiscountRule> {
    return this.http.patch<DiscountRule>(`${API_URL}/discount-rules/${id}`, payload);
  }

  archive(id: number, version: number): Observable<DiscountRule> {
    return this.http.delete<DiscountRule>(`${API_URL}/discount-rules/${id}`, { params: new HttpParams().set('version', version) });
  }

  /** Re-applies the current rules to every active enrollment without a manual discount. */
  applyToActiveEnrollments(): Observable<{ updated_enrollments: number }> {
    return this.http.post<{ updated_enrollments: number }>(`${API_URL}/discount-rules/apply`, {});
  }
}

/** Short Italian description of what a rule does, e.g. "Fratelli · −20%". */
export function discountLabel(type: DiscountType, value: string): string {
  return type === 'percentage'
    ? `−${Number(value).toLocaleString('it-IT')}%`
    : `−${new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value))}`;
}
