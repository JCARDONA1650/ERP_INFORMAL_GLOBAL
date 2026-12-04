import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { LegalParameters, SaveResult } from './legal.models';

/**
 * Valores legales con los que liquida la empresa.
 *
 * Se consultan y se guardan **por fecha de vigencia**: en enero se crea el juego
 * del año nuevo y el anterior se queda donde estaba, de modo que recalcular una
 * quincena vieja siga dando lo mismo.
 */
@Injectable({ providedIn: 'root' })
export class LegalService {
  private readonly http = inject(HttpClient);
  private readonly base = `${API_URL}/legal/parameters/`;

  load(date: string): Observable<LegalParameters> {
    return this.http.get<LegalParameters>(this.base, { params: new HttpParams().set('date', date) });
  }

  /** Guarda solo los valores que cambiaron, con su fecha de vigencia. */
  save(effectiveFrom: string, values: Record<string, string>): Observable<SaveResult> {
    return this.http.put<SaveResult>(this.base, { effective_from: effectiveFrom, values });
  }

  /** Deja de sobrescribir un valor: vuelve a mandar el oficial del país. */
  revert(date: string, path: string): Observable<{ reverted: string }> {
    const params = new HttpParams().set('date', date).set('path', path);
    return this.http.delete<{ reverted: string }>(this.base, { params });
  }
}
