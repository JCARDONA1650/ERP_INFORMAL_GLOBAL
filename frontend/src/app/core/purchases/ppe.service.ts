import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { Page } from '../models/page';
import { PurchaseKind } from './purchases.service';

export interface PpeDelivery {
  id: number;
  employee: number;
  employee_name: string;
  item: string;
  size: string;
  quantity: string;
  delivered_on: string;
  project: number | null;
  project_name: string;
  signed: boolean;
  notes: string;
  created_at: string;
}

export interface PpeDeliveryBody {
  employee: number;
  item: string;
  size: string;
  quantity: string;
  delivered_on: string;
  project?: number | null;
  signed: boolean;
  notes: string;
}

/** A quién hace rato que no se le entrega nada. */
export interface PpePending {
  employee: number;
  employee_name: string;
  last_delivery: string | null;
  days_since: number | null;
}

export interface PpeFilters {
  employee?: number | null;
  project?: number | null;
  from?: string;
  to?: string;
  page?: number;
}

// ── el tablero ──

export interface MonthSpend {
  month: string;
  total: string;
  by_kind: Record<PurchaseKind, string>;
}

export interface ProjectSpend {
  project: number;
  project_name: string;
  purchases: string;
  contract: string;
  /** Null cuando la obra no tiene contrato: un 0 se leería al revés. */
  pct: string | null;
}

export interface SupplierSpend {
  supplier: number;
  supplier_name: string;
  total: string;
  purchases: number;
}

export interface DocumentSplit {
  formal: string;
  informal: string;
  total: string;
  formal_pct: string | null;
  purchases: { formal: number; informal: number };
}

export interface AssetsSummary {
  in_use: number;
  owned: number;
  rented: number;
  owned_cost: string;
  due: {
    asset: number;
    asset_name: string;
    type: string;
    type_display: string;
    due_on: string;
    days_left: number;
  }[];
}

export interface PurchasesOverview {
  currency: string;
  from: string | null;
  to: string | null;
  by_month: { kinds: { value: PurchaseKind; label: string }[]; months: MonthSpend[] };
  by_project: ProjectSpend[];
  top_suppliers: SupplierSpend[];
  documents: DocumentSplit;
  assets: AssetsSummary;
}

/** Dotación entregada y el tablero de compras. */
@Injectable({ providedIn: 'root' })
export class PpeService {
  private readonly http = inject(HttpClient);

  list(filtros: PpeFilters = {}): Observable<Page<PpeDelivery>> {
    let params = new HttpParams();
    if (filtros.employee) params = params.set('employee', filtros.employee);
    if (filtros.project) params = params.set('project', filtros.project);
    if (filtros.from) params = params.set('from', filtros.from);
    if (filtros.to) params = params.set('to', filtros.to);
    if (filtros.page && filtros.page > 1) params = params.set('page', filtros.page);
    return this.http.get<Page<PpeDelivery>>(`${API_URL}/ppe-deliveries/`, { params });
  }

  create(body: PpeDeliveryBody): Observable<PpeDelivery> {
    return this.http.post<PpeDelivery>(`${API_URL}/ppe-deliveries/`, body);
  }

  update(id: number, body: Partial<PpeDeliveryBody>): Observable<PpeDelivery> {
    return this.http.patch<PpeDelivery>(`${API_URL}/ppe-deliveries/${id}/`, body);
  }

  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/ppe-deliveries/${id}/`);
  }

  pending(dias?: number): Observable<{ days: number; workers: PpePending[] }> {
    const params = dias ? new HttpParams().set('days', dias) : undefined;
    return this.http.get<{ days: number; workers: PpePending[] }>(
      `${API_URL}/ppe-deliveries/pending/`,
      { params },
    );
  }

  overview(desde?: string, hasta?: string): Observable<PurchasesOverview> {
    let params = new HttpParams();
    if (desde) params = params.set('from', desde);
    if (hasta) params = params.set('to', hasta);
    return this.http.get<PurchasesOverview>(`${API_URL}/purchases/overview/`, { params });
  }
}
