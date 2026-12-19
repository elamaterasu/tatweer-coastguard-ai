import { Position } from './map-projection';

export type Report = Position & {
  id: string;
  description: string;
  observedAt: string;
  evidenceStatus: string;
  cleanupStatus: string;
  cleanupPending: boolean;
  photoUrls: string[];
  duplicateOf: string | null;
};

export type ReportEvent = {
  id: number;
  kind: string;
  label: string;
  date: string;
  note: string;
  photoUrl: string | null;
  source?: string;
  undone: boolean;
};

export type ReportDetail = Report & {
  history: ReportEvent[];
  canManageConsent: boolean;
  cleanupReportedByVisitor: boolean;
  modelConsent?: boolean;
  category?: string;
};

export const API = '/api/waste/reports';
export const MAX_PHOTOS = 4;
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024;
export const MAX_TOTAL_PHOTO_BYTES = 20 * 1024 * 1024;
const PHOTOS = ['image/jpeg', 'image/png', 'image/webp'];

export function requestKey(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');
}

export function acceptsPhoto(file: File): boolean {
  return PHOTOS.includes(file.type) && file.size > 0 && file.size <= MAX_PHOTO_BYTES;
}

export function encodePhoto(file: File): Promise<{ photoData: string; photoType: string }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener('load', () => resolve({
      photoData: String(reader.result).split(',')[1], photoType: file.type,
    }));
    reader.addEventListener('error', () => reject(new Error('The photo could not be read. Choose it again.')));
    reader.readAsDataURL(file);
  });
}

export function reviewerHeaders(token: string): Record<string, string> {
  return token ? { Authorization: 'Bearer ' + token } : {};
}

export async function wasteJson<T>(path: string, token = '', data?: object): Promise<T> {
  const options: RequestInit = { headers: reviewerHeaders(token), signal: AbortSignal.timeout(data ? 45000 : 8000) };
  if (data) {
    options.method = 'POST';
    options.headers = { ...options.headers, 'Content-Type': 'application/json' };
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error ?? 'The request could not be completed.');
  return result as T;
}

export function serviceError(error: unknown, fallback: string): string {
  return error instanceof Error && !['AbortError', 'TimeoutError', 'TypeError', 'SyntaxError'].includes(error.name)
    ? error.message : fallback;
}
