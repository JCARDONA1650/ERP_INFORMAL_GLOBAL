/**
 * El nombre con el que se guarda una descarga, en el idioma de la pantalla.
 *
 * No va en el diccionario general: ahí las claves son frases de pantalla, y
 * «nomina» o «registro» sueltas traducirían cualquier nodo de texto que dijera
 * eso. Aquí son nombres de archivo y solo eso.
 *
 * Se traduce **la primera palabra**, que es la que dice qué es el archivo; el
 * resto —fechas, identificadores, el nombre de una persona— se queda como
 * está, porque no es idioma.
 */
const EN: Record<string, string> = {
  asistencia: 'attendance',
  certificacion: 'certificate',
  desprendible: 'payslip',
  desprendibles: 'payslips',
  finanzas: 'finance',
  membrete: 'letterhead',
  nomina: 'payroll',
  prestaciones: 'benefits',
  registro: 'ledger',
};

export function nombreArchivo(base: string, enIngles: boolean): string {
  if (!enIngles) return base;
  const corte = base.indexOf('_');
  const primera = corte === -1 ? base : base.slice(0, corte);
  const traducida = EN[primera];
  if (!traducida) return base;
  return corte === -1 ? traducida : traducida + base.slice(corte);
}
