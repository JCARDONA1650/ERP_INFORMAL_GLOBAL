import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';
import { Page } from '../models/page';

/** Qué se compró. Decide la categoría del gasto y, en maquinaria, su ficha. */
export type PurchaseKind = 'material' | 'ppe' | 'tool' | 'equipment';

export const PURCHASE_KINDS: { value: PurchaseKind; label: string }[] = [
  { value: 'material', label: 'Material de obra' },
  { value: 'ppe', label: 'Dotación y EPP' },
  { value: 'tool', label: 'Herramienta menor' },
  { value: 'equipment', label: 'Maquinaria y equipo' },
];

/** Con qué se soporta la compra. Describe el papel, no el régimen de nómina. */
export type DocType = 'formal' | 'informal';

export const DOC_TYPES: { value: DocType; label: string }[] = [
  { value: 'formal', label: 'Factura o documento equivalente' },
  { value: 'informal', label: 'Recibo o cuenta de cobro' },
];

export interface Supplier {
  id: number;
  tax_id: string;
  name: string;
  contact_name: string;
  phone: string;
  email: string;
  city: string;
  notes: string;
  active: boolean;
  purchases: number;
}

export type SupplierBody = Partial<Omit<Supplier, 'id' | 'purchases'>>;

export interface PurchaseCategory {
  id: number;
  name: string;
  kind: PurchaseKind;
  kind_display: string;
  active: boolean;
}

export interface PurchaseLine {
  id?: number;
  description: string;
  quantity: string;
  unit: string;
  unit_price: string;
  amount?: string;
}

export interface Purchase {
  id: number;
  date: string;
  supplier: number;
  supplier_name: string;
  category: number;
  category_name: string;
  category_kind: PurchaseKind;
  project: number;
  project_name: string;
  doc_type: DocType;
  doc_number: string;
  subtotal: string;
  tax: string;
  total: string;
  currency: string;
  notes: string;
  lines: PurchaseLine[];
  /** El gasto que esta compra dejó en Finanzas. */
  expense_id: number | null;
  has_attachment: boolean;
  created_at: string;
}

export interface PurchaseBody {
  date: string;
  supplier: number;
  category: number;
  project: number;
  doc_type: DocType;
  doc_number: string;
  tax: string;
  notes: string;
  lines: PurchaseLine[];
}

export interface PurchaseFilters {
  project?: number | null;
  supplier?: number | null;
  kind?: PurchaseKind | '';
  from?: string;
  to?: string;
  page?: number;
}

/** Compras, proveedores y su catálogo de categorías. */
@Injectable({ providedIn: 'root' })
export class PurchasesService {
  private readonly http = inject(HttpClient);

  list(filtros: PurchaseFilters = {}): Observable<Page<Purchase>> {
    let params = new HttpParams();
    if (filtros.project) params = params.set('project', filtros.project);
    if (filtros.supplier) params = params.set('supplier', filtros.supplier);
    if (filtros.kind) params = params.set('kind', filtros.kind);
    if (filtros.from) params = params.set('from', filtros.from);
    if (filtros.to) params = params.set('to', filtros.to);
    if (filtros.page && filtros.page > 1) params = params.set('page', filtros.page);
    return this.http.get<Page<Purchase>>(`${API_URL}/purchases/`, { params });
  }

  create(body: PurchaseBody): Observable<Purchase> {
    return this.http.post<Purchase>(`${API_URL}/purchases/`, body);
  }

  update(id: number, body: Partial<PurchaseBody>): Observable<Purchase> {
    return this.http.patch<Purchase>(`${API_URL}/purchases/${id}/`, body);
  }

  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/purchases/${id}/`);
  }

  /** El soporte se sube aparte: es un archivo, no un campo del formulario. */
  uploadAttachment(id: number, file: File): Observable<Purchase> {
    const datos = new FormData();
    datos.append('attachment', file);
    return this.http.post<Purchase>(`${API_URL}/purchases/${id}/attachment/`, datos);
  }

  /**
   * El soporte, pedido como archivo y no como enlace.
   *
   * Un `<a href>` no pasa por el interceptor —así que le falta el prefijo de
   * la empresa— y tampoco lleva el token, así que daba 404 primero y 401
   * después. Pidiéndolo por `HttpClient` llegan los dos.
   */
  attachment(id: number): Observable<Blob> {
    return this.http.get(`${API_URL}/purchases/${id}/attachment/`, {
      responseType: 'blob',
    });
  }

  suppliers(soloActivos = true): Observable<Page<Supplier>> {
    const params = soloActivos ? new HttpParams().set('active', 'true') : undefined;
    return this.http.get<Page<Supplier>>(`${API_URL}/suppliers/`, { params });
  }

  createSupplier(body: SupplierBody): Observable<Supplier> {
    return this.http.post<Supplier>(`${API_URL}/suppliers/`, body);
  }

  updateSupplier(id: number, body: SupplierBody): Observable<Supplier> {
    return this.http.patch<Supplier>(`${API_URL}/suppliers/${id}/`, body);
  }

  categories(): Observable<Page<PurchaseCategory>> {
    return this.http.get<Page<PurchaseCategory>>(`${API_URL}/purchase-categories/`, {
      params: new HttpParams().set('active', 'true'),
    });
  }

  createCategory(body: { name: string; kind: PurchaseKind }): Observable<PurchaseCategory> {
    return this.http.post<PurchaseCategory>(`${API_URL}/purchase-categories/`, body);
  }
}
