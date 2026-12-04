import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { Page } from '../models/page';

export type NoveltyKind =
  | 'incapacidad_general'
  | 'incapacidad_laboral'
  | 'licencia_remunerada'
  | 'licencia_no_remunerada'
  | 'vacaciones'
  | 'ausencia'
  | 'suspension';

/** Lo que paga cada tipo por defecto; el servidor lo aplica si no se indica otro. */
export const NOVELTY_KINDS: { value: NoveltyKind; label: string; percentage: string }[] = [
  { value: 'incapacidad_general', label: 'Incapacidad por enfermedad general', percentage: '66.67' },
  { value: 'incapacidad_laboral', label: 'Incapacidad por accidente o enfermedad laboral', percentage: '100' },
  { value: 'licencia_remunerada', label: 'Licencia remunerada', percentage: '100' },
  { value: 'licencia_no_remunerada', label: 'Licencia no remunerada', percentage: '0' },
  { value: 'vacaciones', label: 'Vacaciones', percentage: '100' },
  { value: 'ausencia', label: 'Ausencia injustificada', percentage: '0' },
  { value: 'suspension', label: 'Suspensión', percentage: '0' },
];

export interface Novelty {
  id: number;
  employee: number;
  employee_name: string;
  kind: NoveltyKind;
  kind_display: string;
  start_date: string;
  end_date: string;
  days: number;
  percentage: string;
  notes: string;
  created_at: string;
}

export interface NoveltyBody {
  employee: number;
  kind: NoveltyKind;
  start_date: string;
  end_date: string;
  percentage?: string;
  notes?: string;
}

/** Incapacidades, licencias, vacaciones y ausencias: lo que cambia un pago. */
@Injectable({ providedIn: 'root' })
export class NoveltiesService {
  private readonly http = inject(HttpClient);
  private readonly base = `${API_URL}/payroll/novelties/`;

  list(filtros: { employee?: number | ''; from?: string; to?: string } = {}): Observable<Page<Novelty>> {
    let params = new HttpParams().set('page_size', 200);
    if (filtros.employee) params = params.set('employee', filtros.employee);
    if (filtros.from) params = params.set('from', filtros.from);
    if (filtros.to) params = params.set('to', filtros.to);
    return this.http.get<Page<Novelty>>(this.base, { params });
  }

  create(body: NoveltyBody): Observable<Novelty> {
    return this.http.post<Novelty>(this.base, body);
  }

  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}${id}/`);
  }
}
