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
  /** latest answer right, not yet sure (missing on servers older than the progress update) */
  right?: number;
  /** latest answer wrong */
  wrong?: number;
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
  totals: { families: number; seen: number; sure: number; due: number; right?: number; wrong?: number };
  chapters: ChapterProgress[];
  recentExams: ExamSummary[];
  activeExam: { id: string; profile: string } | null;
  /** null until an exam date is set */
  countdown?: Countdown | null;
}

export interface Countdown { examDate: string; daysLeft: number; newToday: number; dailyTarget: number | null }

export interface Stats {
  today: string;
  totals: { answers: number; correct: number; practice: number; exam: number; activeDays: number; streak: number; todayAnswers: number };
  daily: { date: string; answers: number; correct: number }[];
  chapters: { id: ChapterId; name: string; answers: number; correct: number }[];
  confidence: { key: 'sure' | 'unsure' | 'guess'; answers: number; correct: number }[];
  /** missing on servers older than the self-assessment update */
  calibration?: {
    answers: number; sureRight: number; sureWrong: number; notSureRight: number; notSureWrong: number;
    match: number | null; overconfidence: number | null; underconfidence: number | null; gamma: number | null;
    daily: { date: string; answers: number; match: number | null; overconfidence: number | null }[];
  };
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
  /** false: answered before it was due – level and ranking unchanged */
  counted: boolean;
}

export type FamilyState = 'new' | 'wrong' | 'right' | 'sure';

export interface CatalogueItem {
  id: string;
  chapter: ChapterId;
  section: string;
  family: string;
  variant: string | null;
  question: string;
  image: boolean;
  /** false: excluded from exams and practice (defect in the source) */
  playable: boolean;
  state: FamilyState;
  level: number;
  /** answers to this question (practice + exam) */
  answers: number;
  correct: number;
  lastAnswered: string | null;
}

export interface Catalogue {
  chapters: { id: ChapterId; name: string }[];
  questions: CatalogueItem[];
}

export interface QuestionBrief { id: string; variant: string | null; question: string; playable: boolean }

export interface QuestionDetail {
  question: Omit<Question, 'options'> & {
    section: string;
    variant: string | null;
    options: { key: OptionKey; text: string; correct: boolean }[];
    correct: OptionKey[];
    notes: string[];
    playable: boolean;
  };
  card: {
    state: FamilyState; level: number; due: string | null; isDue: boolean;
    seen: number; correct: number; wrong: number;
    lastResult: 'right' | 'wrong' | null; lastConfidence: Confidence | null; lastSeen: string | null;
  };
  variants: QuestionBrief[];
  similar: QuestionBrief[];
  history: {
    ts: string; source: 'practice' | 'exam'; qid: string; correct: boolean;
    confidence: Confidence | null; examId: string | null;
    /** null for answers recorded before selections were stored */
    selected: OptionKey[] | null;
  }[];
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
  stats: () => request<Stats>('/api/stats'),
  questions: () => request<Catalogue>('/api/questions'),
  question: (id: string) => request<QuestionDetail>(`/api/questions/${encodeURIComponent(id)}`),
  lights: () => request<import('./lights/types').LightsData>('/api/lights'),
  lightsAnswer: (item: string, correct: boolean) =>
    request<{ state: string; levelBefore: number; levelAfter: number; dueInDays: number }>('/api/lights/answer', {
      method: 'POST',
      body: JSON.stringify({ item, correct }),
    }),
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
  setExamDate: (examDate: string | null) =>
    request<{ examDate: string | null }>('/api/settings', { method: 'PUT', body: JSON.stringify({ examDate }) }),
  practiceAnswer: (id: string, selected: OptionKey[], confidence: Confidence | null) =>
    request<PracticeFeedback>('/api/practice/answer', {
      method: 'POST',
      body: JSON.stringify({ id, selected, confidence }),
    }),
};

export const CHAPTER_ORDER: ChapterId[] = ['A', 'B', 'C', 'D', 'E', 'F', 'M', 'S'];
