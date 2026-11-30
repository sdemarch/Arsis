import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

const API_URL = '/api/v1/updates';

export interface UpdateStatus {
  readonly enabled: boolean;
  readonly current_version: string;
  readonly available: boolean;
  readonly latest_version: string | null;
  readonly release_notes: string | null;
}

@Injectable({ providedIn: 'root' })
export class UpdatesService {
  constructor(private readonly http: HttpClient) {}

  status(): Observable<UpdateStatus> { return this.http.get<UpdateStatus>(`${API_URL}/status`); }
  install(): Observable<void> { return this.http.post<void>(`${API_URL}/install`, {}); }
}
