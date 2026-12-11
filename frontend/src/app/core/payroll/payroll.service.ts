import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { Page } from '../models/page';

export type PeriodStatus = 'OPEN' | 'CLOSED';

/** Modo de liquidación del periodo. Lo que permite cada plan viene de «Mi plan». */
export type PayrollRegime =
  | 'informal'
  | 'us_hourly'
  | 'co_formal'
  | 'co_prima'
  | 'co_cesantias'
  | 'co_intereses'
  | 'co_vacaciones'
  | 'co_liquidacion';

export const REGIME_NAMES: Record<PayrollRegime, string> = {
  informal: 'Informal (horas × tarifa)',
  us_hourly: 'Estados Unidos por hora',
  co_formal: 'Colombia nómina legal',
  co_prima: 'Colombia · prima de servicios',
  co_cesantias: 'Colombia · cesantías',
  co_intereses: 'Colombia · intereses de cesantías',
  co_vacaciones: 'Colombia · vacaciones',
  co_liquidacion: 'Colombia · liquidación definitiva',
};

/** Las que liquidan una prestación en vez del mes trabajado. */
export const BENEFIT_REGIMES: PayrollRegime[] = [
  'co_prima',
  'co_cesantias',
  'co_intereses',
  'co_vacaciones',
  'co_liquidacion',
];

/**
 * Rango que suele querer cada liquidación, para no teclearlo a mano.
 * Es una propuesta: las fechas se siguen pudiendo cambiar.
 */
export function suggestedRange(regime: PayrollRegime, today = new Date()): [string, string] | null {
  const year = today.getFullYear();
  const half = today.getMonth() < 6;
  switch (regime) {
    case 'co_prima':
      return half ? [`${year}-01-01`, `${year}-06-30`] : [`${year}-07-01`, `${year}-12-31`];
    case 'co_cesantias':
    case 'co_intereses':
    case 'co_vacaciones':
      return [`${year}-01-01`, `${year}-12-31`];
    default:
      return null;
  }
}

export interface PayrollPeriod {
  id: number;
  start_date: string;
  end_date: string;
  project: number | null;
  project_name: string | null;
  regime: PayrollRegime;
  status: PeriodStatus;
  /** null = lo que corresponda al régimen. */
  posts_expense: boolean | null;
  /** Lo que de verdad va a pasar al cerrar, ya resuelto. */
  charges_finance: boolean;
  is_benefit_settlement: boolean;
  created_at: string;
  closed_at: string | null;
  closed_by: string | null;
}

/** Una partida del cálculo: lo que explica de dónde sale el pago. */
export interface LineConcept {
  id: number;
  code: string;
  name: string;
  kind: 'earning' | 'deduction' | 'employer' | 'provision';
  quantity: string;
  rate: string;
  amount: string;
  detail: string;
}

export interface PayrollLine {
  id: number;
  employee: { id: number; full_name: string; document_id: string | null };
  minutes: number;
  hours: string;
  days: number;
  hourly_rate: string;
  currency: string;
  base_amount: string;
  adjustment: string;
  notes: string;
  /** Lo que se le paga: neto más el ajuste. */
  total: string;
  earnings_amount: string;
  deductions_amount: string;
  employer_amount: string;
  provisions_amount: string;
  /** Lo que le cuesta a la empresa: devengado, aportes y provisiones. */
  employer_cost: string;
  /** Avisos del cálculo: no bloquean el pago, lo señalan. */
  warnings: string[];
  /** El contrato paga menos del mínimo legal del país. */
  below_minimum?: boolean;
  concepts: LineConcept[];
}

/** Nombre de cada tipo de partida en el desprendible. */
export const CONCEPT_KIND_NAMES: Record<LineConcept['kind'], string> = {
  earning: 'Devengado',
  deduction: 'Deducciones',
  employer: 'Aportes de la empresa',
  provision: 'Provisiones',
};

export interface PayrollPeriodDetail extends PayrollPeriod {
  lines: PayrollLine[];
  totals: Record<string, string>;
}

export interface NewPeriod {
  start_date: string;
  end_date: string;
  project: number | null;
  regime?: PayrollRegime;
  posts_expense?: boolean | null;
}

@Injectable({ providedIn: 'root' })
export class PayrollService {
  private readonly http = inject(HttpClient);
  private readonly base = `${API_URL}/payroll`;

  list(
    status?: PeriodStatus | '',
    page = 1,
    month = '',
    regime: PayrollRegime | '' = '',
  ): Observable<Page<PayrollPeriod>> {
    let params = new HttpParams();
    if (status) params = params.set('status', status);
    if (month) params = params.set('month', month);
    if (regime) params = params.set('regime', regime);
    if (page > 1) params = params.set('page', page);
    return this.http.get<Page<PayrollPeriod>>(`${this.base}/periods/`, { params });
  }

  create(body: NewPeriod): Observable<PayrollPeriod> {
    return this.http.post<PayrollPeriod>(`${this.base}/periods/`, body);
  }

  detail(id: number): Observable<PayrollPeriodDetail> {
    return this.http.get<PayrollPeriodDetail>(`${this.base}/periods/${id}/`);
  }

  recalculate(id: number): Observable<PayrollPeriodDetail> {
    return this.http.post<PayrollPeriodDetail>(`${this.base}/periods/${id}/recalculate/`, {});
  }

  /**
   * Cierra el periodo.
   *
   * Con `confirmBelowMinimum` se cierra aunque haya contratos por debajo del
   * salario mínimo: el servidor devuelve 409 la primera vez, con los nombres,
   * y quien cierra tiene que responder por ello.
   */
  close(id: number, confirmBelowMinimum = false): Observable<PayrollPeriodDetail> {
    return this.http.post<PayrollPeriodDetail>(`${this.base}/periods/${id}/close/`, {
      confirm_below_minimum: confirmBelowMinimum,
    });
  }

  reopen(id: number): Observable<PayrollPeriodDetail> {
    return this.http.post<PayrollPeriodDetail>(`${this.base}/periods/${id}/reopen/`, {});
  }

  /**
   * Borra un periodo **abierto**. Uno cerrado no: el servidor responde 409.
   *
   * Crear un periodo con el régimen o las fechas equivocadas es fácil, y hasta
   * ahora se quedaba en la lista para siempre.
   */
  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/periods/${id}/`);
  }

  adjust(lineId: number, amount: string, reason: string): Observable<PayrollLine> {
    return this.http.post<PayrollLine>(`${this.base}/lines/${lineId}/adjust/`, { amount, reason });
  }
}
