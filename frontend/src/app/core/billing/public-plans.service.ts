import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';

export interface PlanLimit {
  label: string;
  value: string;
}

/** Tarifa de lista del plan, en la moneda del país. */
export interface PlanPublicPrice {
  currency: string;
  monthly: string;
  yearly: string;
  /** Lo que se ahorra quien paga el año de una vez. */
  yearly_saving: string;
  /** Ese ahorro contado en meses: «dos meses gratis». */
  yearly_months_free: number;
}

export interface PublicPlan {
  code: string;
  name: string;
  description: string;
  country: string;
  country_name: string;
  currency: string;
  /** Nulo cuando todavía no tiene tarifa cargada: la pantalla dice «Consultar». */
  price: PlanPublicPrice | null;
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
