/** Una fecha ISO como se lee en pantalla: 31/12/2026. */
export function fechaCorta(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(`${iso}T00:00:00`).toLocaleDateString();
}
