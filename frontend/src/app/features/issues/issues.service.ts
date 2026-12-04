import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

const API_URL = '/api/v1/issues';

export interface IssueWrite {
  readonly title: string;
  readonly body: string;
}

export interface CreatedIssue {
  readonly number: number;
  readonly url: string;
}

@Injectable({ providedIn: 'root' })
export class IssuesService {
  constructor(private readonly http: HttpClient) {}

  create(payload: IssueWrite): Observable<CreatedIssue> {
    return this.http.post<CreatedIssue>(API_URL, payload);
  }
}
