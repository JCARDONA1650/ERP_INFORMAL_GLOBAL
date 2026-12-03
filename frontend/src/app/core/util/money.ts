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
