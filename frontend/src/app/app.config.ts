import {
  ApplicationConfig,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
  inject,
} from '@angular/core';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  provideRouter,
  withComponentInputBinding,
  withInMemoryScrolling,
} from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { routes } from './app.routes';
import { authInterceptor } from './core/auth/auth.interceptor';
import { expiredInterceptor } from './core/billing/expired.interceptor';
import { tenantInterceptor } from './core/tenant/tenant.interceptor';
import { AuthService } from './core/auth/auth.service';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(
      routes,
      withComponentInputBinding(),
      // Cambiar de pantalla empieza arriba; volver atrás, donde se estaba.
      withInMemoryScrolling({
        scrollPositionRestoration: 'enabled',
        anchorScrolling: 'enabled',
      }),
    ),
    // Orden: primero la empresa (/api/t/<empresa>/), luego el token y, por fuera,
    // la guardia que lleva a la pantalla de plan vencido cuando llega un 402.
    provideHttpClient(
      withInterceptors([tenantInterceptor, authInterceptor, expiredInterceptor]),
    ),
    // Recupera la sesión (si hay refresh token) antes de resolver las rutas protegidas.
    provideAppInitializer(() => firstValueFrom(inject(AuthService).restoreSession())),
  ],
};
