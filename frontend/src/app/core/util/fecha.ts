/** Una fecha ISO como se lee en pantalla: 31/12/2026. */
export function fechaCorta(iso: string | null | undefined): string {
  if (!iso) return '—';
  // Con dos cifras siempre: «15/03/2027» y «31/12/2026» se comparan de un
  // vistazo en una columna; «15/3/2027» y «31/12/2026», no.
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}
