/**
 * Presentación de importes según la moneda.
 *
 * El peso colombiano no se parte en centavos: mostrar «COP 1.250.000,00» es ruido
 * y, peor, sugiere una precisión que el pago real no tiene. El dólar sí los lleva.
 * Cada moneda usa además la separación de miles de su país.
 */
const DECIMALS: Record<string, number> = { COP: 0, USD: 2 };
const LOCALES: Record<string, string> = { COP: 'es-CO', USD: 'en-US' };

const DEFAULT_DECIMALS = 2;
const DEFAULT_LOCALE = 'es';

export function decimalsFor(currency: string | null | undefined): number {
  return DECIMALS[(currency ?? '').toUpperCase()] ?? DEFAULT_DECIMALS;
}

/** "1234.5" + "USD" -> "USD 1,234.50"; "1250000" + "COP" -> "COP 1.250.000". */
export function formatMoney(
  value: string | number | null | undefined,
  currency: string,
): string {
  const code = (currency ?? '').toUpperCase();
  const amount = Number(value ?? 0);
  const decimals = decimalsFor(code);
  return new Intl.NumberFormat(LOCALES[code] ?? DEFAULT_LOCALE, {
    style: 'currency',
    currency: code || 'USD',
    currencyDisplay: 'code',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number.isFinite(amount) ? amount : 0);
}

/**
 * El idioma del **número**, que no es el de la interfaz.
 *
 * Una empresa colombiana escribe «4.180» y «7,5» aunque esté viendo la
 * aplicación en inglés: el separador de miles es del país del dinero, no del
 * idioma de quien mira. `es-US` —que es lo que parece lógico y no lo es—
 * formatea como el inglés: «4,180».
 */
export function localeFor(currency: string | null | undefined): string {
  return LOCALES[(currency ?? '').toUpperCase()] ?? DEFAULT_LOCALE;
}

/** «4180» + «COP» → «4.180»; + «USD» → «4,180». */
export function formatNumber(
  value: number | string | null | undefined,
  currency: string,
  decimals = 0,
): string {
  const n = Number(value ?? 0);
  return new Intl.NumberFormat(localeFor(currency), {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number.isFinite(n) ? n : 0);
}

/** «86.8» + «COP» → «86,8 %». El porcentaje siempre con un decimal. */
export function formatPercent(
  value: number | string | null | undefined,
  currency: string,
): string {
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  return `${formatNumber(n, currency, 1)} %`;
}

/** «10100000» + «COP» → «10,1 M». Para los ejes, donde no cabe la cifra entera. */
export function formatCompact(
  value: number | string | null | undefined,
  currency: string,
): string {
  const n = Number(value ?? 0);
  return new Intl.NumberFormat(localeFor(currency), {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(Number.isFinite(n) ? n : 0);
}
