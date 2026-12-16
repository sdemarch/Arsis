import { HttpClient } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

const API_URL = '/api/v1';

export interface GeneralSettings {
  readonly organization_name: string;
  readonly organization_name_version: number;
  readonly archive_google_drive_url: string;
  readonly archive_google_drive_url_version: number;
  readonly default_theme: 'light' | 'dark';
  readonly default_theme_version: number;
}

export interface ResponsibleUser {
  readonly id: number;
  readonly email: string;
  readonly display_name: string;
  readonly is_active: boolean;
  readonly last_login_at: string | null;
  readonly version: number;
}

/** Fuel reimbursement for drivers: round-trip km of the place × rate, + % per passenger. */
export interface MileageRules {
  /** Activity type codes whose drivers get the mileage reimbursement. */
  readonly enabled_types: readonly string[];
  readonly rate_per_km: string;
  readonly passenger_bonus_pct: number;
  readonly max_bonus_passengers: number;
}

export interface ActivityRefundRules {
  /** Amount per recorded attendance, by activity type code (every active type is listed). */
  readonly amounts: Readonly<Record<string, string>>;
  readonly mileage: MileageRules;
  readonly version: number;
}

@Injectable({ providedIn: 'root' })
export class SettingsService {
  readonly general = signal<GeneralSettings | null>(null);

  constructor(private readonly http: HttpClient) {}

  loadGeneral(): Observable<GeneralSettings> {
    return this.http.get<GeneralSettings>(`${API_URL}/settings/general`).pipe(
      tap((settings) => this.general.set(settings)),
    );
  }

  saveGeneral(settings: GeneralSettings): Observable<GeneralSettings> {
    return this.http.put<GeneralSettings>(`${API_URL}/settings/general`, settings).pipe(
      tap((updated) => this.general.set(updated)),
    );
  }

  responsibleUsers(): Observable<ResponsibleUser[]> {
    return this.http.get<ResponsibleUser[]>(`${API_URL}/settings/responsible-users`);
  }

  addResponsibleUser(payload: { email: string; display_name: string; password: string }): Observable<ResponsibleUser> {
    return this.http.post<ResponsibleUser>(`${API_URL}/settings/responsible-users`, payload);
  }

  updateResponsibleUser(id: number, payload: { is_active: boolean; version: number }): Observable<ResponsibleUser> {
    return this.http.patch<ResponsibleUser>(`${API_URL}/settings/responsible-users/${id}`, payload);
  }

  activityRefundRules(): Observable<ActivityRefundRules> {
    return this.http.get<ActivityRefundRules>(`${API_URL}/settings/activity-refund-rules`);
  }

  saveActivityRefundRules(rules: ActivityRefundRules): Observable<ActivityRefundRules> {
    return this.http.put<ActivityRefundRules>(`${API_URL}/settings/activity-refund-rules`, rules);
  }
}
