/** Tipo de un valor legal: decide cómo se escribe y cómo se valida. */
export type LegalFieldKind =
  | 'money'
  | 'percent'
  | 'multiplier'
  | 'hours'
  | 'time'
  | 'integer'
  | 'boolean'
  | 'text';

export interface LegalField {
  path: string;
  label: string;
  kind: LegalFieldKind;
  group: string;
  help: string;
  required: boolean;
  /** Tope del porcentaje. Nulo = el de siempre, 100. */
  maximum: string | null;
}

export interface LegalSetSummary {
  id: number;
  name: string;
  effective_from: string;
  notes: string;
}

/** De dónde sale cada bloque de valores. */
export type ValueOrigin = 'oficial' | 'empresa';

export interface LegalParameters {
  country: 'CO' | 'US';
  date: string;
  groups: string[];
  schema: LegalField[];
  /** Lo que de verdad usa la nómina: lo oficial con lo propio encima. */
  values: Record<string, unknown>;
  origin: Record<string, ValueOrigin>;
  official_set: LegalSetSummary | null;
  company_set: LegalSetSummary | null;
  company_values: Record<string, unknown>;
  /** Valores obligatorios que todavía faltan para liquidar con las reglas del país. */
  missing: string[];
}

export interface SaveResult {
  saved: string[];
  set: LegalSetSummary;
}

/** Lee un valor anidado por su ruta: `"arl.clase_v"`. */
export function readPath(values: Record<string, unknown> | null | undefined, path: string): unknown {
  let actual: unknown = values ?? {};
  for (const parte of path.split('.')) {
    if (actual === null || typeof actual !== 'object') return null;
    actual = (actual as Record<string, unknown>)[parte];
    if (actual === undefined) return null;
  }
  return actual ?? null;
}
