import {
  ApplicationConfig,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
  inject,
} from '@angular/core';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { routes } from './app.routes';
import { authInterceptor } from './core/auth/auth.interceptor';
import { tenantInterceptor } from './core/tenant/tenant.interceptor';
import { AuthService } from './core/auth/auth.service';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withComponentInputBinding()),
    // El de empresa va primero: pone /api/t/<empresa>/ y después se añade el token.
    provideHttpClient(withInterceptors([tenantInterceptor, authInterceptor])),
    // Recupera la sesión (si hay refresh token) antes de resolver las rutas protegidas.
    provideAppInitializer(() => firstValueFrom(inject(AuthService).restoreSession())),
  ],
};
