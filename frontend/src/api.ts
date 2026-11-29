// Typed client for the FastAPI backend (backend/fb2app/main.py).

export type ChapterId = 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'M' | 'S';
export type OptionKey = 'a' | 'b' | 'c' | 'd';
export type Confidence = 'sure' | 'unsure' | 'guess';

export interface Profile {
  id: string;
  name: string;
  description: string;
  total: number;
  durationMinutes: number;
  quotas: Partial<Record<ChapterId, number>>;
  passOverall: number;
  passPerChapter: number;
}

export interface Meta {
  dataset: { version: string; questions: number; families: number };
  chapters: { id: ChapterId; name: string; official_name: string; part: string; questions: number; families: number }[];
  profiles: Profile[];
  srs: { intervals: Record<string, number>; unsureDays: number; sureLevel: number };
}

export interface ChapterProgress {
  id: ChapterId;
  name: string;
  part: string;
  families: number;
  seen: number;
  sure: number;
  due: number;
  mastery: number;
}

export interface ExamSummary {
  id: string;
  profile: string;
  submittedAt: string;
  correct: number;
  total: number;
  ratio: number;
  passed: boolean;
  failedChapters: ChapterId[];
}

export interface Dashboard {
  today: string;
  totals: { families: number; seen: number; sure: number; due: number };
  chapters: ChapterProgress[];
  recentExams: ExamSummary[];
  activeExam: { id: string; profile: string } | null;
}

export interface Question {
  id: string;
  chapter: ChapterId;
  chapterName: string;
  question: string;
  image: string | null;
  options: { key: OptionKey; text: string }[];
  family: string;
  variants: number;
  siblings: number;
  page: number;
  index?: number;
  level?: number;
}

export interface GradedQuestion {
  id: string;
  chapter: ChapterId;
  given: OptionKey[];
  expected: OptionKey[];
  correct: boolean;
}

export interface ExamResult {
  correct: number;
  total: number;
  ratio: number;
  passed: boolean;
  chapters: Record<ChapterId, { correct: number; total: number; ratio: number; passed: boolean }>;
  questions: GradedQuestion[];
}

export interface Exam {
  id: string;
  status: 'running' | 'submitted' | 'abandoned';
  profile: Profile;
  startedAt: string;
  submittedAt: string | null;
  remainingSeconds: number | null;
  questions: Question[];
  answers: Record<string, OptionKey[]>;
  flagged: string[];
  result?: ExamResult;
  usedSeconds?: number;
}

export interface PracticeSession {
  mode: string;
  chapter: ChapterId | null;
  available: number;
  questions: Question[];
}

export interface PracticeFeedback {
  correct: boolean;
  correctKeys: OptionKey[];
  extra: OptionKey[];
  missing: OptionKey[];
  levelBefore: number;
  levelAfter: number;
  due: string;
  dueInDays: number;
  siblingsPulled: number;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') detail = body.detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  meta: () => request<Meta>('/api/meta'),
  dashboard: () => request<Dashboard>('/api/dashboard'),
  exams: () => request<ExamSummary[]>('/api/exams'),
  createExam: (profile: string) => request<Exam>('/api/exams', { method: 'POST', body: JSON.stringify({ profile }) }),
  exam: (id: string) => request<Exam>(`/api/exams/${id}`),
  saveAnswer: (id: string, qid: string, selected: OptionKey[], flagged?: boolean) =>
    request<{ ok: true; savedAt: string }>(`/api/exams/${id}/answers/${qid}`, {
      method: 'PUT',
      body: JSON.stringify({ selected, flagged }),
    }),
  submitExam: (id: string) => request<Exam>(`/api/exams/${id}/submit`, { method: 'POST' }),
  practiceSession: (params: { mode: string; chapter?: string; size?: number }) => {
    const q = new URLSearchParams({ mode: params.mode, size: String(params.size ?? 10) });
    if (params.chapter) q.set('chapter', params.chapter);
    return request<PracticeSession>(`/api/practice/session?${q}`);
  },
  practiceAnswer: (id: string, selected: OptionKey[], confidence: Confidence | null) =>
    request<PracticeFeedback>('/api/practice/answer', {
      method: 'POST',
      body: JSON.stringify({ id, selected, confidence }),
    }),
};

export const CHAPTER_ORDER: ChapterId[] = ['A', 'B', 'C', 'D', 'E', 'F', 'M', 'S'];
