import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';

export interface PlanLimit {
  label: string;
  value: string;
}

export interface PublicPlan {
  code: string;
  name: string;
  description: string;
  country: string;
  country_name: string;
  currency: string;
  limits: PlanLimit[];
  regimes: string[];
  functions: string[];
}

export interface PlanCountry {
  country: string;
  country_name: string;
  currency: string;
  plans: PublicPlan[];
}

/**
 * Los planes para quien todavía no es cliente.
 *
 * Es la única llamada de la aplicación que va **sin sesión**, igual que la
 * política de datos: quien la mira aún no tiene usuario, que es justo el
 * motivo por el que la mira.
 */
@Injectable({ providedIn: 'root' })
export class PublicPlansService {
  private readonly http = inject(HttpClient);

  list(): Observable<{ countries: PlanCountry[] }> {
    return this.http.get<{ countries: PlanCountry[] }>(`${API_URL}/plans/`);
  }
}
