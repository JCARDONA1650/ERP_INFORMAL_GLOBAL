import { CountryCode, Role } from '../../core/auth/auth.models';

export interface NavItem {
  label: string;
  path: string;
  /** Roles que ven el ítem. Vacío = todos los autenticados. */
  roles: readonly Role[];
  /** Países donde tiene sentido. Vacío = en todos. */
  countries?: readonly CountryCode[];
}

/** Menú lateral. Las rutas son relativas a la empresa: /<empresa>/<path>. */
export const NAV_ITEMS: readonly NavItem[] = [
  { label: 'Inicio', path: 'inicio', roles: [] },
  { label: 'Asistencia', path: 'asistencia', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Marcar por trabajador', path: 'marcar-asistido', roles: ['Supervisor', 'Administrador'] },
  { label: 'Proyectos', path: 'proyectos', roles: ['Administrador', 'RRHH'] },
  { label: 'QR de obra', path: 'proyectos/qr', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Nómina', path: 'nomina', roles: ['Administrador', 'RRHH'] },
  { label: 'Finanzas', path: 'finanzas', roles: ['Administrador'] },
  { label: 'Reportes', path: 'reportes', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Trabajadores', path: 'trabajadores', roles: ['Administrador', 'RRHH'] },
  { label: 'Usuarios', path: 'usuarios', roles: ['Administrador'] },
  // Las novedades solo cuentan en la nómina formal colombiana.
  { label: 'Novedades', path: 'novedades', roles: ['Administrador', 'RRHH'], countries: ['CO'] },
  { label: 'Parámetros legales', path: 'parametros-legales', roles: ['Administrador', 'RRHH'] },
  { label: 'Mi plan', path: 'mi-plan', roles: [] },
] as const;
