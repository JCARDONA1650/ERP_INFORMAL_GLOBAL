import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { map } from 'rxjs/operators';

import { API_URL } from '../config/api';
import { Page } from '../models/page';
import { AdminCompany, AdminSubscription, AdminUser, Overview, Plan, PlanPrice } from './billing.models';

const ADMIN = `${API_URL}/admin`;

/**
 * Panel de la plataforma. Estas rutas no llevan empresa: trabajan con todas a la
 * vez, y solo responden al Super Admin.
 */
@Injectable({ providedIn: 'root' })
export class AdminService {
  private readonly http = inject(HttpClient);

  overview(): Observable<Overview> {
    return this.http.get<Overview>(`${ADMIN}/overview/`);
  }

  // ── planes ──

  /** El catálogo es corto; se pide entero y se devuelve ya desempaquetado. */
  plans(): Observable<Plan[]> {
    return this.http
      .get<Page<Plan>>(`${ADMIN}/plans/`, { params: { page_size: 200 } })
      .pipe(map((page) => page.results));
  }

  createPlan(data: Partial<Plan>): Observable<Plan> {
    return this.http.post<Plan>(`${ADMIN}/plans/`, data);
  }

  updatePlan(id: number, data: Partial<Plan>): Observable<Plan> {
    return this.http.patch<Plan>(`${ADMIN}/plans/${id}/`, data);
  }

  setPrice(planId: number, price: Partial<PlanPrice>): Observable<PlanPrice> {
    return this.http.post<PlanPrice>(`${ADMIN}/plans/${planId}/prices/`, price);
  }

  removePrice(priceId: number): Observable<void> {
    return this.http.delete<void>(`${ADMIN}/prices/${priceId}/`);
  }

  // ── empresas ──

  companies(): Observable<AdminCompany[]> {
    return this.http
      .get<Page<AdminCompany>>(`${ADMIN}/companies/`, { params: { page_size: 200 } })
      .pipe(map((page) => page.results));
  }

  createCompany(data: Partial<AdminCompany>): Observable<AdminCompany> {
    return this.http.post<AdminCompany>(`${ADMIN}/companies/`, data);
  }

  company(slug: string): Observable<AdminCompany> {
    return this.http.get<AdminCompany>(`${ADMIN}/companies/${slug}/`);
  }

  // ── administradores de la empresa ──

  /**
   * Una empresa recién creada no tiene a nadie dentro: su primer Administrador
   * lo da de alta la plataforma. De ahí en adelante, ese Administrador crea al
   * resto desde «Usuarios», dentro de la empresa.
   */
  companyAdmins(slug: string): Observable<AdminUser[]> {
    return this.http.get<AdminUser[]>(`${ADMIN}/companies/${slug}/admins/`);
  }

  createCompanyAdmin(slug: string, data: Record<string, string>): Observable<AdminUser> {
    return this.http.post<AdminUser>(`${ADMIN}/companies/${slug}/admins/`, data);
  }

  resetCompanyAdminPassword(slug: string, userId: number): Observable<AdminUser> {
    return this.http.post<AdminUser>(`${ADMIN}/companies/${slug}/admins/${userId}/reset-password/`, {});
  }

  // ── suscripción ──

  activate(slug: string, data: Record<string, unknown>): Observable<AdminSubscription> {
    return this.http.post<AdminSubscription>(`${ADMIN}/companies/${slug}/activate/`, data);
  }

  renew(slug: string, until: string): Observable<AdminSubscription> {
    return this.http.post<AdminSubscription>(`${ADMIN}/companies/${slug}/renew/`, { until });
  }

  suspend(slug: string, reason: string): Observable<AdminSubscription> {
    return this.http.post<AdminSubscription>(`${ADMIN}/companies/${slug}/suspend/`, { reason });
  }

  reactivate(slug: string): Observable<AdminSubscription> {
    return this.http.post<AdminSubscription>(`${ADMIN}/companies/${slug}/reactivate/`, {});
  }
}
