import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { tap } from 'rxjs/operators';

import { API_URL } from '../config/api';

export type NotificationLevel = 'info' | 'warning' | 'critical';

export interface AppNotification {
  id: number;
  kind: string;
  level: NotificationLevel;
  title: string;
  body: string;
  company: string | null;
  company_name: string | null;
  read_at: string | null;
  created_at: string;
}

interface NotificationsResponse {
  unread: number;
  results: AppNotification[];
}

/**
 * Avisos de la persona, no de la empresa: una misma cuenta puede tener avisos de
 * varias empresas, así que se piden una sola vez y no una por empresa. Por eso la
 * ruta es global y el interceptor de empresa no la toca.
 */
@Injectable({ providedIn: 'root' })
export class NotificationsService {
  private readonly http = inject(HttpClient);

  readonly items = signal<AppNotification[]>([]);
  readonly unread = signal(0);

  load(): void {
    this.http.get<NotificationsResponse>(`${API_URL}/notifications/`).subscribe({
      next: (res) => {
        this.items.set(res.results);
        this.unread.set(res.unread);
      },
      // Un fallo al traer los avisos no debe romper la pantalla: se queda sin ellos.
      error: () => undefined,
    });
  }

  markAllRead(): void {
    this.http
      .post<{ marked: number }>(`${API_URL}/notifications/read/`, {})
      .pipe(tap(() => this.unread.set(0)))
      .subscribe({
        next: () => this.load(),
        error: () => undefined,
      });
  }
}
