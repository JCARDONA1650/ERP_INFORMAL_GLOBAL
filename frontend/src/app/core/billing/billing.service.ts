import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { BillingStatus } from './billing.models';

/** Plan de la empresa activa: qué incluye, cuánto se lleva usado y hasta cuándo vale. */
@Injectable({ providedIn: 'root' })
export class BillingService {
  private readonly http = inject(HttpClient);

  status(): Observable<BillingStatus> {
    // El interceptor de empresa le pone delante /api/t/<empresa>/.
    return this.http.get<BillingStatus>(`${API_URL}/billing/status/`);
  }
}
