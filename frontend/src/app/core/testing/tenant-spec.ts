import { TestBed } from '@angular/core/testing';

import { Company, Role } from '../auth/auth.models';
import { AuthService } from '../auth/auth.service';
import { CompanyService } from '../tenant/company.service';

export const DEMO_SLUG = 'demo';

export const testCompany = (
  role: Role | null,
  slug = DEMO_SLUG,
  country: 'CO' | 'US' = 'US',
): Company =>
  country === 'CO'
    ? { slug, name: 'Demo', country, currency: 'COP', language: 'es', timezone: 'America/Bogota', role }
    : { slug, name: 'Demo', country, currency: 'USD', language: 'en', timezone: 'America/New_York', role };

/**
 * Deja la sesión iniciada y una empresa activa, como quedaría tras el login y
 * `companyGuard`. El rol es el que tiene en **esa** empresa.
 */
export function signInAs(
  role: Role | null,
  slug = DEMO_SLUG,
  country: 'CO' | 'US' = 'US',
): void {
  const auth = TestBed.inject(AuthService);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (auth as any)._user.set({
    id: 1,
    username: 'u',
    full_name: 'U',
    roles: role ? [role] : [],
    companies: [testCompany(role, slug, country)],
  });
  TestBed.inject(CompanyService).select(slug);
}
