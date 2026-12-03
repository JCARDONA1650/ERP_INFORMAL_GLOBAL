import { decimalsFor, formatMoney } from './money';

/** Quita los espacios raros que algunos entornos meten entre el código y la cifra. */
const plain = (text: string) => text.replace(/ | /g, ' ');

describe('formatMoney', () => {
  it('el dólar lleva centavos y separación de miles inglesa', () => {
    const out = plain(formatMoney('1234.5', 'USD'));
    expect(out).toContain('USD');
    expect(out).toContain('1,234.50');
  });

  it('el peso colombiano no lleva centavos', () => {
    const out = plain(formatMoney('1250000', 'COP'));
    expect(out).toContain('COP');
    expect(out).toContain('1.250.000');
    expect(out).not.toContain(',00');
  });

  it('en pesos redondea en lugar de mostrar decimales', () => {
    expect(plain(formatMoney('1250000.6', 'COP'))).toContain('1.250.001');
  });

  it('tolera valores vacíos o inválidos', () => {
    expect(plain(formatMoney(null, 'USD'))).toContain('0.00');
    expect(plain(formatMoney('abc', 'USD'))).toContain('0.00');
    expect(plain(formatMoney(null, 'COP'))).toContain('0');
  });

  it('una moneda desconocida usa dos decimales', () => {
    expect(decimalsFor('EUR')).toBe(2);
    expect(decimalsFor('')).toBe(2);
    expect(decimalsFor(null)).toBe(2);
  });

  it('no distingue mayúsculas', () => {
    expect(decimalsFor('cop')).toBe(0);
  });
});
