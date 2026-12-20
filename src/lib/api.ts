export type User = { id: string; name: string; email: string };
export type Tank = { id: string; name: string; fishCount: number; volume: number | null; temperature: number | null };
export type FishRecord = { id: string; tankId: string; name: string; notes: string | null; active: boolean; createdAt: string };
export type Analysis = { id: string; filename: string; tankId: string; viewType: 'side' | 'top'; status: string; progress: number; createdAt: string };
export type AnalysisStatus = { id: string; status: string; progress: number; error: string; resultAvailable: boolean };
export type AnalysisFish = { id: string; stressScore?: number; verdict?: string; metrics?: Record<string, number | null>; events?: Array<{ startSec: number; endSec: number; behaviour: string; cause?: string; suggestion?: string; severity?: string }>; faceCrop?: string };
export type AnalysisDetectionBox = { x1: number; y1: number; x2: number; y2: number; confidence: number };
export type AnalysisDetectionFrame = { frameIndex: number; timeSec: number | null; detectionCount: number; boxes: AnalysisDetectionBox[] };
export type AnalysisDetectionSummary = {
  sampledFrames: number;
  framesWithDetections: number;
  totalBoxes: number;
  peakBoxesPerFrame: number;
  meanBoxesPerSampledFrame: number;
  meanDetectionConfidence: number | null;
  sampleFps: number | null;
  confidenceThreshold: number;
  iouThreshold: number;
  maxDetectionsPerFrame: number;
  sourceFpsAvailable: boolean;
};
export type AnalysisResult = {
  mode: string;
  durationSec: number | null;
  fps: number | null;
  viewType: string;
  fish: AnalysisFish[];
  warnings: string[];
  generatedAt: string;
  annotatedVideoKey?: string;
  modelVersion?: string;
  detectionSummary?: AnalysisDetectionSummary;
  detectionFrames?: AnalysisDetectionFrame[];
};
export type EventRecord = { id: string; tankId: string; analysisId: string; trackId: string | null; trackLabel: string | null; startSeconds: number; endSeconds: number; behaviour: string; possibleCause: string | null; suggestion: string | null; severity: 'LOW' | 'MEDIUM' | 'HIGH'; resolved: boolean; createdAt: string };
export type NotificationRecord = { id: string; analysisId: string | null; eventId: string | null; type: string; title: string; message: string; readAt: string | null; createdAt: string };
export type StorageItem = { id: string; tankId: string; filename: string; status: string; fileSizeBytes: number; viewType: string; fishName: string | null; createdAt: string; deletedAt: string | null; purgeAt: string | null; errorMessage: string | null };
export type StorageOverview = { quotaBytes: number; usedBytes: number; activeBytes: number; recycleBinBytes: number; availableBytes: number; videos: StorageItem[]; recycleBin: StorageItem[] };
export type FishUploadOptions = { tankId: string; viewType: 'side' | 'top'; fishName?: string; seenBefore: boolean };
type UploadProgress = (percent: number) => void;

const API_BASE_URL = (import.meta.env.VITE_API_ORIGIN || '').replace(/\/$/, '');
const apiUrl = (path: string) => `${API_BASE_URL}${path}`;

function putVideo(url: string, file: File, headers: Record<string, string>, onProgress?: UploadProgress) {
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('PUT', url);
    Object.entries(headers).forEach(([key, value]) => xhr.setRequestHeader(key, value));
    xhr.upload.onprogress = event => { if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100)); };
    xhr.onload = () => xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new ApiError(xhr.status, 'The video could not be uploaded to secure storage. Please retry.'));
    xhr.onerror = () => { csrfToken = null; reject(new ApiError(0, 'The upload connection was interrupted. Check your connection and retry.')); };
    xhr.onabort = () => { csrfToken = null; reject(new ApiError(0, 'The upload was cancelled.')); };
    xhr.send(file);
  });
}

async function uploadLocalVideo(file: File, options: FishUploadOptions, onProgress?: UploadProgress): Promise<string> {
  const token = await getCsrf();
  const form = new FormData();
  form.append('file', file);
  form.append('tankId', options.tankId);
  form.append('viewType', options.viewType);
  if (options.fishName?.trim()) form.append('fishName', options.fishName.trim());
  form.append('seenBefore', String(options.seenBefore));

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', apiUrl('/api/analyses'));
    xhr.withCredentials = true;
    xhr.setRequestHeader('X-XSRF-TOKEN', token);
    xhr.upload.onprogress = event => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      // Spring Security may clear/rotate the XSRF cookie after every unsafe request.
      csrfToken = null;
      let parsed: unknown;
      try { parsed = JSON.parse(xhr.responseText); } catch { /* handled as an invalid API response below */ }
      const body = parsed && typeof parsed === 'object'
        ? parsed as { analysisId?: string; detail?: string; message?: string; error?: string }
        : {};
      if (xhr.status >= 200 && xhr.status < 300 && typeof body.analysisId === 'string') {
        onProgress?.(100);
        resolve(body.analysisId);
        return;
      }
      reject(new ApiError(xhr.status, body.detail || body.message || body.error || 'The video could not be uploaded. Please retry.'));
    };
    xhr.onerror = () => { csrfToken = null; reject(new ApiError(0, 'The upload connection was interrupted. Check your connection and retry.')); };
    xhr.onabort = () => { csrfToken = null; reject(new ApiError(0, 'The upload was cancelled.')); };
    xhr.send(form);
  });
}

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.name = 'ApiError'; this.status = status; }
}

async function getCsrf(): Promise<string> {
  if (csrfToken) return csrfToken;
  if (!csrfRequest) {
    csrfRequest = fetch(apiUrl('/api/auth/csrf'), { credentials: 'include', cache: 'no-store' })
      .then(async response => {
        if (!response.ok) throw new ApiError(response.status, 'Could not initialise a secure session.');
        const body = await response.json() as { token: string };
        csrfToken = body.token;
        return body.token;
      })
      .finally(() => { csrfRequest = null; });
  }
  return csrfRequest;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) headers.set('X-XSRF-TOKEN', await getCsrf());
  const unsafeMethod = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  let response: Response;
  try {
    response = await fetch(apiUrl(path), { ...init, method, headers, credentials: 'include' });
  } finally {
    // Reset on success and network failure. Spring can expire/rotate the XSRF cookie
    // during an unsafe request, so never reuse its token for the next write.
    if (unsafeMethod) csrfToken = null;
  }
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get('content-type') || '';
  const body = contentType.includes('application/json') ? await response.json().catch(() => null) : await response.text().catch(() => '');
  if (!response.ok) {
    const message = typeof body === 'string' ? body : body?.detail || body?.message || body?.error || `Request failed (${response.status})`;
    throw new ApiError(response.status, message);
  }
  return body as T;
}

export const api = {
  // Wake the sleeping free-tier API while the user enters credentials.
  async warm() { await getCsrf(); },
  async me() { return request<User>('/api/auth/me'); },
  async login(email: string, password: string) {
    await getCsrf();
    return request<User>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
  },
  async register(name: string, email: string, password: string) {
    await getCsrf();
    return request<User>('/api/auth/register', { method: 'POST', body: JSON.stringify({ name, email, password }) });
  },
  async logout() { await request<{ message: string }>('/api/auth/logout', { method: 'POST' }); csrfToken = null; },
  tanks: {
    list: () => request<Tank[]>('/api/tanks'),
    create: (input: { name: string; fishCount: number; volume?: number; temperature?: number }) =>
      request<Tank>('/api/tanks', { method: 'POST', body: JSON.stringify(input) }),
    update: (id: string, input: { name: string; fishCount: number; volume?: number; temperature?: number }) =>
      request<Tank>(`/api/tanks/${id}`, { method: 'PUT', body: JSON.stringify(input) }),
    delete: (id: string) => request<void>(`/api/tanks/${id}`, { method: 'DELETE' }),
  },
  fish: {
    list: (tankId: string) => request<FishRecord[]>(`/api/tanks/${tankId}/fish`),
    create: (tankId: string, name: string, notes?: string) => request<FishRecord>(`/api/tanks/${tankId}/fish`, { method: 'POST', body: JSON.stringify({ name, notes }) }),
    rename: (id: string, name: string, notes?: string) => request<FishRecord>(`/api/fish/${id}`, { method: 'PATCH', body: JSON.stringify({ name, notes }) }),
    archive: (id: string) => request<void>(`/api/fish/${id}`, { method: 'DELETE' }),
  },
  analyses: {
    list: () => request<Analysis[]>('/api/analyses'),
    status: (id: string) => request<AnalysisStatus>(`/api/analyses/${id}`),
    result: (id: string) => request<AnalysisResult>(`/api/analyses/${id}/result`),
    videoUrl: async (id: string) => (await request<{ videoUrl: string }>(`/api/analyses/${id}/video-url`)).videoUrl,
    annotatedVideoUrl: async (id: string) => (await request<{ videoUrl: string }>(`/api/analyses/${id}/annotated-video-url`)).videoUrl,
    cropUrl: async (id: string, filename: string) => (await request<{ imageUrl: string }>(`/api/analyses/${id}/crops/${encodeURIComponent(filename)}`)).imageUrl,
    upload: async (file: File, options: FishUploadOptions, onProgress?: UploadProgress) => {
      if (import.meta.env.DEV) return uploadLocalVideo(file, options, onProgress);
      const ext = file.name.split('.').pop()?.toLowerCase() || '';
      const contentType = file.type || ({ mp4: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm' } as Record<string, string>)[ext] || '';
      const intent = await request<{ analysisId: string; uploadUrl: string; requiredHeaders: Record<string, string> }>('/api/analyses/upload-intents', {
        method: 'POST',
        body: JSON.stringify({
          filename: file.name,
          contentType,
          fileSizeBytes: file.size,
          tankId: options.tankId,
          viewType: options.viewType,
          fishName: options.fishName || null,
          seenBefore: options.seenBefore,
        }),
      });
      await putVideo(intent.uploadUrl, file, intent.requiredHeaders, onProgress);
      await request(`/api/analyses/${intent.analysisId}/complete`, { method: 'POST' });
      return intent.analysisId;
    },
    tracks: (id: string) => request<unknown[]>(`/api/analyses/${id}/tracks`),
  },
  events: {
    list: (analysisId?: string, tankId?: string) => { const params = new URLSearchParams(); if (analysisId) params.set('analysisId', analysisId); if (tankId) params.set('tankId', tankId); return request<EventRecord[]>('/api/events' + (params.size ? '?' + params.toString() : '')); },
    resolve: (id: string) => request<EventRecord>(`/api/events/${id}/resolve`, { method: 'PATCH' }),
  },
  notifications: {
    list: () => request<{ items: NotificationRecord[]; unreadCount: number }>('/api/notifications'),
    read: (id: string) => request<NotificationRecord>(`/api/notifications/${id}/read`, { method: 'PATCH' }),
    readAll: () => request<{ message: string }>('/api/notifications/read-all', { method: 'PATCH' }),
  },
  storage: {
    overview: () => request<StorageOverview>('/api/storage'),
    remove: (id: string) => request<StorageItem>(`/api/videos/${id}`, { method: 'DELETE' }),
    restore: (id: string) => request<StorageItem>(`/api/videos/${id}/restore`, { method: 'POST' }),
  },
};
