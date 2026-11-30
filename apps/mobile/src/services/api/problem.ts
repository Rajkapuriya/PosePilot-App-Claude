/** Parsing of the backend's RFC 9457 problem+json error bodies. */

export interface Problem {
  status: number;
  code: string;
  title: string;
  detail?: string;
  requestId?: string;
  errors?: { loc: (string | number)[]; msg: string; type: string }[];
}

export const NETWORK_ERROR = 'NETWORK_ERROR';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function toProblem(status: number | string, body: unknown): Problem {
  const numeric = typeof status === 'number' ? status : 0;
  if (isRecord(body) && typeof body.code === 'string') {
    return {
      status: numeric,
      code: body.code,
      title: typeof body.title === 'string' ? body.title : 'Error',
      detail: typeof body.detail === 'string' ? body.detail : undefined,
      requestId: typeof body.request_id === 'string' ? body.request_id : undefined,
      errors: Array.isArray(body.errors) ? (body.errors as Problem['errors']) : undefined,
    };
  }
  if (typeof status === 'string') {
    return { status: 0, code: NETWORK_ERROR, title: 'Network error' };
  }
  return { status: numeric, code: `HTTP_${numeric}`, title: 'Unexpected error' };
}

/** RTK Query error object -> Problem (handles FetchBaseQueryError and SerializedError). */
export function problemFromError(error: unknown): Problem {
  if (isRecord(error) && 'status' in error) {
    const status = error.status as number | string;
    return toProblem(status, error.data);
  }
  if (isRecord(error) && typeof error.problemCode === 'string') {
    return { status: 0, code: error.problemCode, title: 'Upload failed' };
  }
  return { status: 0, code: 'UNKNOWN', title: 'Unexpected error' };
}
