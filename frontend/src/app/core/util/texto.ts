/**
 * Una lista como se escribe: «el proveedor, la categoría **y** la obra».
 *
 * Unir con comas hasta el final se lee como una enumeración a medio terminar.
 */
export function enumerar(partes: readonly string[], union = 'y'): string {
  if (partes.length <= 1) return partes[0] ?? '';
  return `${partes.slice(0, -1).join(', ')} ${union} ${partes[partes.length - 1]}`;
}
