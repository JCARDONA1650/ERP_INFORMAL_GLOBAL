import { Component, OnInit, inject, signal } from '@angular/core';

import { NotificationsService } from '../../core/notifications/notifications.service';

/** Campana de avisos del encabezado: cuántos hay sin leer y cuáles son. */
@Component({
  selector: 'app-notifications-bell',
  template: `
    <div class="bell">
      <button
        class="btn btn--ghost bell__button"
        type="button"
        [attr.aria-expanded]="abierta()"
        [attr.aria-label]="etiqueta()"
        (click)="alternar()"
      >
        Avisos
        @if (api.unread() > 0) {
          <span class="bell__count">{{ api.unread() }}</span>
        }
      </button>

      @if (abierta()) {
        <div class="bell__panel" role="dialog" aria-label="Avisos">
          <header>
            <strong>Avisos</strong>
            @if (api.unread() > 0) {
              <button class="btn btn--ghost btn--sm" type="button" (click)="api.markAllRead()">
                Marcar todo como leído
              </button>
            }
          </header>
          <ul>
            @for (a of api.items(); track a.id) {
              <li [class.is-unread]="!a.read_at" [class]="'level-' + a.level">
                <strong>{{ a.title }}</strong>
                <p>{{ a.body }}</p>
                @if (a.company_name) {
                  <small>{{ a.company_name }}</small>
                }
              </li>
            } @empty {
              <li class="bell__empty">No tienes avisos.</li>
            }
          </ul>
        </div>
      }
    </div>
  `,
  styles: `
    .bell {
      position: relative;
    }
    .bell__count {
      min-width: 20px;
      padding: 0 6px;
      border-radius: 999px;
      background: var(--danger);
      color: #fff;
      font-size: 12px;
      font-weight: 700;
      line-height: 20px;
      text-align: center;
    }
    .bell__panel {
      position: absolute;
      right: 0;
      top: calc(100% + 8px);
      z-index: 20;
      width: min(380px, 85vw);
      max-height: 60vh;
      overflow: auto;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
      box-shadow: var(--shadow);
    }
    .bell__panel header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
    }
    .bell__panel ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    .bell__panel li {
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
      border-left: 3px solid transparent;
    }
    .bell__panel li:last-child {
      border-bottom: none;
    }
    .bell__panel li.is-unread {
      background: rgba(201, 168, 76, 0.07);
    }
    .bell__panel li.level-warning {
      border-left-color: var(--accent);
    }
    .bell__panel li.level-critical {
      border-left-color: var(--danger);
    }
    .bell__panel p {
      margin: 4px 0 0;
      font-size: 13px;
      color: var(--muted);
      white-space: pre-line;
    }
    .bell__panel small {
      color: var(--muted);
      font-size: 12px;
    }
    .bell__empty {
      color: var(--muted);
      font-size: 13px;
    }
  `,
})
export class NotificationsBell implements OnInit {
  protected readonly api = inject(NotificationsService);
  protected readonly abierta = signal(false);

  ngOnInit(): void {
    this.api.load();
  }

  protected alternar(): void {
    const siguiente = !this.abierta();
    this.abierta.set(siguiente);
    if (siguiente) this.api.load();
  }

  protected etiqueta(): string {
    const sin = this.api.unread();
    return sin > 0 ? `Avisos (${sin} sin leer)` : 'Avisos';
  }
}
