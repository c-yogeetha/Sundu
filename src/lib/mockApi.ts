export type Tank = {
  id: string;
  name: string;
  fishCount: number;
  temperature?: number;
  volume?: number;
};

export type UploadDraft = {
  id: string;
  filename: string;
  size: number;
  view: 'side' | 'top';
  tankId: string;
  fishName?: string;
  seenBefore: boolean;
  createdAt: string;
};

const TANKS_KEY = 'sundu-preview-tanks';
const UPLOADS_KEY = 'sundu-preview-uploads';

function read<T>(key: string, fallback: T): T {
  try {
    const value = localStorage.getItem(key);
    return value ? (JSON.parse(value) as T) : fallback;
  } catch {
    return fallback;
  }
}

function write<T>(key: string, value: T) {
  localStorage.setItem(key, JSON.stringify(value));
}

export const mockApi = {
  async listTanks(): Promise<Tank[]> {
    return read<Tank[]>(TANKS_KEY, []);
  },
  async createTank(input: Omit<Tank, 'id'>): Promise<Tank> {
    const tanks = read<Tank[]>(TANKS_KEY, []);
    const tank = { ...input, id: crypto.randomUUID() };
    write(TANKS_KEY, [...tanks, tank]);
    return tank;
  },
  async listUploads(): Promise<UploadDraft[]> {
    return read<UploadDraft[]>(UPLOADS_KEY, []);
  },
  async saveUpload(input: Omit<UploadDraft, 'id' | 'createdAt'>): Promise<UploadDraft> {
    const uploads = read<UploadDraft[]>(UPLOADS_KEY, []);
    const upload = { ...input, id: crypto.randomUUID(), createdAt: new Date().toISOString() };
    write(UPLOADS_KEY, [upload, ...uploads]);
    return upload;
  },
  async previewSignIn(name: string, email: string): Promise<void> {
    // Preview-only identity. Real authentication is implemented in the Spring Boot phase.
    sessionStorage.setItem('sundu-preview-user', JSON.stringify({ name, email }));
  },
};
