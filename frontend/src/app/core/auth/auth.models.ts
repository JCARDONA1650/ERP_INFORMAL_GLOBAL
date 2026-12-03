export type Role = 'SuperAdmin' | 'Administrador' | 'RRHH' | 'Supervisor';

export type CountryCode = 'CO' | 'US';

/** Empresa a la que el usuario puede entrar, con su rol allí. */
export interface Company {
  slug: string;
  name: string;
  country: CountryCode;
  currency: string;
  language: 'es' | 'en';
  timezone: string;
  role: Role | null;
}

export interface User {
  id: number;
  username: string;
  full_name: string;
  /** Roles en la empresa de la petición; el rol que manda es el de `companies`. */
  roles: Role[];
  /** Empresas a las que tiene acceso. Vacío = sin acceso a ninguna. */
  companies: Company[];
  is_superuser?: boolean;
  /** Contraseña temporal: debe cambiarla antes de usar la app. */
  must_change_password?: boolean;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: User;
}

export interface RefreshResponse {
  access: string;
  refresh?: string;
}
