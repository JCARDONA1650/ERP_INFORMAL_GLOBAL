import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { Page } from '../models/page';

/** Cómo se consiguió la máquina. La alquilada no se deprecia ni se da de baja. */
export type Acquisition = 'cash' | 'credit' | 'leasing' | 'rental';

export type AssetStatus = 'active' | 'repair' | 'sold' | 'retired';

/** Lo que le pasa a una máquina. Los tipos los manda el servidor: son los del país. */
export type AssetEventType =
  | 'maintenance'
  | 'insurance'
  | 'soat'
  | 'tax_filing'
  | 'instalment'
  | 'transfer'
  | 'hourmeter'
  | 'retirement';

export interface Choice<T extends string = string> {
  value: T;
  label: string;
}

/** Un campo que pide este país. Igual que en los parámetros legales. */
export interface AssetField {
  key: string;
  label: string;
  kind: 'text' | 'date' | 'number' | 'boolean';
  group: string;
  help: string;
}

export interface AssetSchema {
  country: string;
  groups: string[];
  schema: AssetField[];
  acquisitions: Choice<Acquisition>[];
  statuses: Choice<AssetStatus>[];
  event_types: Choice<AssetEventType>[];
  /** Lo que un Supervisor puede apuntar desde la obra. */
  supervisor_event_types: AssetEventType[];
}

export interface NextDue {
  type: AssetEventType;
  type_display: string;
  due_on: string;
  days_left: number;
}

export interface Asset {
  id: number;
  name: string;
  brand: string;
  model: string;
  year: number | null;
  serial: string;
  engine_serial: string;
  acquisition: Acquisition;
  acquisition_display: string;
  /** Solo para el Administrador: el Supervisor no ve dinero. */
  purchase?: number | null;
  supplier: number | null;
  supplier_name: string;
  cost?: string;
  currency: string;
  bought_on: string | null;
  in_service_on: string | null;
  useful_life_months: number | null;
  project: number | null;
  project_name: string;
  hourmeter: number;
  status: AssetStatus;
  status_display: string;
  is_owned: boolean;
  notes: string;
  country_data: Record<string, string | boolean>;
  next_due: NextDue | null;
  created_at: string;
}

export type AssetBody = Partial<
  Pick<
    Asset,
    | 'name'
    | 'brand'
    | 'model'
    | 'year'
    | 'serial'
    | 'engine_serial'
    | 'acquisition'
    | 'supplier'
    | 'cost'
    | 'bought_on'
    | 'in_service_on'
    | 'useful_life_months'
    | 'project'
    | 'hourmeter'
    | 'status'
    | 'notes'
    | 'country_data'
  >
>;

export interface AssetEvent {
  id: number;
  type: AssetEventType;
  type_display: string;
  date: string;
  due_on: string | null;
  cost?: string | null;
  hourmeter: number | null;
  notes: string;
  days_left: number | null;
  expense_id: number | null;
  created_at: string;
}

export interface AssetEventBody {
  type: AssetEventType;
  date: string;
  due_on?: string | null;
  cost?: string | null;
  hourmeter?: number | null;
  notes?: string;
}

export interface AssetAlert {
  asset: number;
  asset_name: string;
  type: AssetEventType;
  type_display: string;
  due_on: string;
  days_left: number;
}

export interface AssetFilters {
  project?: number | null;
  status?: AssetStatus | '';
  search?: string;
  page?: number;
}

/**
 * Equipos: la máquina como ficha, no solo como gasto.
 *
 * Los importes no se esconden en la pantalla: el servidor no los manda cuando
 * quien pregunta es un Supervisor. Por eso `cost` es opcional.
 */
@Injectable({ providedIn: 'root' })
export class AssetsService {
  private readonly http = inject(HttpClient);

  list(filtros: AssetFilters = {}): Observable<Page<Asset>> {
    let params = new HttpParams();
    if (filtros.project) params = params.set('project', filtros.project);
    if (filtros.status) params = params.set('status', filtros.status);
    if (filtros.search) params = params.set('search', filtros.search);
    if (filtros.page && filtros.page > 1) params = params.set('page', filtros.page);
    return this.http.get<Page<Asset>>(`${API_URL}/assets/`, { params });
  }

  create(body: AssetBody): Observable<Asset> {
    return this.http.post<Asset>(`${API_URL}/assets/`, body);
  }

  update(id: number, body: AssetBody): Observable<Asset> {
    return this.http.patch<Asset>(`${API_URL}/assets/${id}/`, body);
  }

  /** Qué pide este país en una ficha, y las listas que usa la pantalla. */
  schema(): Observable<AssetSchema> {
    return this.http.get<AssetSchema>(`${API_URL}/assets/schema/`);
  }

  /**
   * Quita un evento mal apuntado, con su gasto si lo tenía.
   *
   * Solo el Administrador. Un costo de más o una fecha que no era se quedaba
   * para siempre en la historia de la máquina, que es lo que después se mira
   * para decidir si se repara o se da de baja.
   */
  removeEvent(assetId: number, eventId: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/assets/${assetId}/events/${eventId}/`);
  }

  events(id: number): Observable<AssetEvent[]> {
    return this.http.get<AssetEvent[]>(`${API_URL}/assets/${id}/events/`);
  }

  addEvent(id: number, body: AssetEventBody): Observable<AssetEvent> {
    return this.http.post<AssetEvent>(`${API_URL}/assets/${id}/events/`, body);
  }

  /** Lo que vence pronto o ya venció, de las máquinas que se pueden ver. */
  alerts(dias?: number): Observable<AssetAlert[]> {
    const params = dias ? new HttpParams().set('days', dias) : undefined;
    return this.http.get<AssetAlert[]>(`${API_URL}/assets/alerts/`, { params });
  }
}
