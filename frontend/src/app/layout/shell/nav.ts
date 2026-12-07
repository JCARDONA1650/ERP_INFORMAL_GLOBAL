import { CountryCode, Role } from '../../core/auth/auth.models';

export interface NavItem {
  label: string;
  path: string;
  /** Nombre del trazo en `app-nav-icon`. Plegado el menú, es lo único que se ve. */
  icon: string;
  /** Roles que ven el ítem. Vacío = todos los autenticados. */
  roles: readonly Role[];
  /** Países donde tiene sentido. Vacío = en todos. */
  countries?: readonly CountryCode[];
}

/** Menú lateral. Las rutas son relativas a la empresa: /<empresa>/<path>. */
export const NAV_ITEMS: readonly NavItem[] = [
  { label: 'Inicio', path: 'inicio', icon: 'inicio', roles: [] },
  { label: 'Asistencia', path: 'asistencia', icon: 'asistencia', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Marcar por trabajador', path: 'marcar-asistido', icon: 'marcar-asistido', roles: ['Supervisor', 'Administrador'] },
  { label: 'Proyectos', path: 'proyectos', icon: 'proyectos', roles: ['Administrador', 'RRHH'] },
  { label: 'QR de obra', path: 'proyectos/qr', icon: 'qr', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Nómina', path: 'nomina', icon: 'nomina', roles: ['Administrador', 'RRHH'] },
  { label: 'Compras', path: 'compras', icon: 'compras', roles: ['Administrador'] },
  { label: 'Equipos', path: 'equipos', icon: 'equipos', roles: ['Administrador', 'Supervisor'] },
  { label: 'Dotación', path: 'dotacion', icon: 'dotacion', roles: ['Administrador', 'RRHH', 'Supervisor'] },
  { label: 'Proveedores', path: 'proveedores', icon: 'proveedores', roles: ['Administrador'] },
  { label: 'Finanzas', path: 'finanzas', icon: 'finanzas', roles: ['Administrador'] },
  { label: 'Reportes', path: 'reportes', icon: 'reportes', roles: ['Supervisor', 'Administrador', 'RRHH'] },
  { label: 'Trabajadores', path: 'trabajadores', icon: 'trabajadores', roles: ['Administrador', 'RRHH'] },
  { label: 'Usuarios', path: 'usuarios', icon: 'usuarios', roles: ['Administrador'] },
  // Las novedades solo cuentan en la nómina formal colombiana.
  { label: 'Novedades', path: 'novedades', icon: 'novedades', roles: ['Administrador', 'RRHH'], countries: ['CO'] },
  { label: 'Membrete', path: 'membrete', icon: 'membrete', roles: ['Administrador'] },
  { label: 'Parámetros legales', path: 'parametros-legales', icon: 'parametros', roles: ['Administrador', 'RRHH'] },
  { label: 'Mi plan', path: 'mi-plan', icon: 'plan', roles: [] },
] as const;
