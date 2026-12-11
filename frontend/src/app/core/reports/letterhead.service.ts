import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../config/api';

/** Qué imagen se sube o se quita. */
export type LetterheadImage = 'logo' | 'signature_image';

export interface Letterhead {
  signature_name: string;
  signature_title: string;
  show_signature_in_payroll: boolean;
  accent_color: string;
  header_lines: string;
  footer_text: string;
  has_logo: boolean;
  has_signature: boolean;
  company_name: string;
  /** Lo que va a salir bajo el nombre, ya resuelto con los datos de la empresa. */
  header_preview: string[];
  updated_at: string;
}

export type LetterheadBody = Partial<
  Pick<
    Letterhead,
    | 'signature_name'
    | 'signature_title'
    | 'show_signature_in_payroll'
    | 'accent_color'
    | 'header_lines'
    | 'footer_text'
  >
>;

/**
 * El membrete de la empresa.
 *
 * Las imágenes se suben aparte de los datos, como el soporte de una compra:
 * primero se guarda lo que se escribió y después se cargan los archivos.
 */
@Injectable({ providedIn: 'root' })
export class LetterheadService {
  private readonly http = inject(HttpClient);
  private readonly base = `${API_URL}/letterhead/`;

  get(): Observable<Letterhead> {
    return this.http.get<Letterhead>(this.base);
  }

  save(body: LetterheadBody): Observable<Letterhead> {
    return this.http.patch<Letterhead>(this.base, body);
  }

  upload(field: LetterheadImage, file: File): Observable<Letterhead> {
    const datos = new FormData();
    datos.append('field', field);
    datos.append('file', file);
    return this.http.post<Letterhead>(this.base, datos);
  }

  remove(field: LetterheadImage): Observable<Letterhead> {
    return this.http.delete<Letterhead>(this.base, {
      params: new HttpParams().set('field', field),
    });
  }

  /** El PDF de muestra: el documento de verdad con datos inventados. */
  preview(): Observable<Blob> {
    return this.http.get(`${this.base}preview/`, { responseType: 'blob' });
  }
}
