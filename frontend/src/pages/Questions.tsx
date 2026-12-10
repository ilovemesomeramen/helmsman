import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  api, CHAPTER_ORDER, type CatalogueItem, type ChapterId, type FamilyState, type OptionKey, type QuestionDetail,
} from '../api';
import { PageHeader } from '../components/PageHeader';
import { ProgressBar, ProgressLegend, STATE_LABEL } from '../components/Progress';
import { errorSummary, isTypingTarget, LETTERS, OptionList, QuestionFigure } from '../components/Question';
import { LightsLink } from '../components/LightsLink';
import { LoadError } from '../components/LoadError';
import { IconBack, IconInfo, IconNext, IconSearch } from '../components/icons';
import { inDays, longDate, num, pct } from '../format';

const PAGE = 150;

type StateFilter = 'all' | FamilyState | 'answered';
const STATE_FILTERS: { id: StateFilter; label: string }[] = [
  { id: 'all', label: 'Alle' },
  { id: 'new', label: 'Neu' },
  { id: 'wrong', label: 'Falsch' },
  { id: 'right', label: 'Richtig' },
  { id: 'sure', label: 'Sicher' },
];
type Sort = 'catalogue' | 'recent' | 'mistakes';
const SORTS: { id: Sort; label: string }[] = [
  { id: 'catalogue', label: 'Katalog' },
  { id: 'recent', label: 'Zuletzt beantwortet' },
  { id: 'mistakes', label: 'Meiste Fehler' },
];
const CONF_LABEL = { sure: 'sicher', unsure: 'unsicher', guess: 'geraten' } as const;

/** Lower-case, umlauts kept, whitespace collapsed – for a forgiving text search. */
const norm = (s: string) => s.toLowerCase().replace(/\s+/g, ' ').trim();

const textMatcher = (text: string) => {
  const t = norm(text);
  if (!t) return () => true;
  return (q: CatalogueItem) => q.id.toLowerCase().startsWith(t) || norm(q.question).includes(t);
};
const matchesState = (q: CatalogueItem, s: StateFilter) => s === 'all' || (s === 'answered' ? q.answers > 0 : q.state === s);

/** The list's filter settings, as kept in its URL search params. */
function readFilters(params: URLSearchParams) {
  return {
    chapter: (params.get('kapitel') as ChapterId | null) ?? null,
    state: (params.get('stand') as StateFilter | null) ?? 'all',
    sort: (params.get('sort') as Sort | null) ?? 'catalogue',
    text: params.get('q') ?? '',
  };
}

/** The questions the list shows for these settings, in its order – shared with the detail page's prev/next. */
function filterCatalogue(all: CatalogueItem[], { chapter, state, sort, text }: ReturnType<typeof readFilters>): CatalogueItem[] {
  const matchesText = textMatcher(text);
  const out = all.filter((q) => (!chapter || q.chapter === chapter) && matchesState(q, state) && matchesText(q));
  if (sort === 'recent') {
    return out.filter((q) => q.lastAnswered).sort((a, b) => (b.lastAnswered! < a.lastAnswered! ? -1 : 1));
  }
  if (sort === 'mistakes') {
    return out.filter((q) => q.answers - q.correct > 0)
      .sort((a, b) => (b.answers - b.correct) - (a.answers - a.correct) || a.correct / a.answers - b.correct / b.answers);
  }
  return out;
}

// ---------------------------------------------------------------------- list

export function QuestionBrowser() {
  const [params, setParams] = useSearchParams();
  const filters = readFilters(params);
  const { chapter, state, sort, text } = filters;
  const [limit, setLimit] = useState(PAGE);
  const location = useLocation();
  const cat = useQuery({ queryKey: ['questions'], queryFn: api.questions, refetchOnMount: 'always' });

  const set = (key: string, value: string | null) => {
    const next = new URLSearchParams(params);
    if (value === null || value === '') next.delete(key); else next.set(key, value);
    setParams(next, { replace: true });
    setLimit(PAGE);
  };

  const all = cat.data?.questions ?? [];
  const names = Object.fromEntries((cat.data?.chapters ?? []).map((c) => [c.id, c.name])) as Record<ChapterId, string>;

  // Counts per chapter (respecting the state filter) and per state (respecting the chapter), so each control shows what it would yield.
  const matchesText = useMemo(() => textMatcher(text), [text]);
  const filtered = useMemo(() => filterCatalogue(all, filters), [all, chapter, state, sort, text]);

  const chapterCount = (id: ChapterId | null) => all.filter((q) => (!id || q.chapter === id) && matchesState(q, state) && matchesText(q)).length;
  const stateCount = (s: StateFilter) => all.filter((q) => (!chapter || q.chapter === chapter) && matchesState(q, s) && matchesText(q)).length;

  // Progress of the current chapter selection, by question family (the unit of learning).
  const progress = useMemo(() => {
    const fams = new Map<string, FamilyState>();
    for (const q of all) if ((!chapter || q.chapter === chapter) && q.playable) fams.set(q.family, q.state);
    const n = { families: fams.size, seen: 0, sure: 0, right: 0, wrong: 0 };
    for (const s of fams.values()) { if (s !== 'new') n.seen++; if (s !== 'new') n[s]++; }
    return n;
  }, [all, chapter]);

  const answeredQuestions = all.filter((q) => q.answers > 0).length;

  return (
    <>
      <PageHeader kicker="ÖSV-Fragensammlung" title="Fragenkatalog"
        actions={<Link to={chapter ? `/ueben?kapitel=${chapter}` : '/ueben'} className="btn btn-secondary">{chapter ? `${chapter} üben` : 'Üben'}</Link>} />
      {cat.isError && <LoadError what="Fragenkatalog" />}
      {cat.data && (
        <>
          <section className="kpi-grid" aria-label="Überblick">
            <div className="card kpi">
              <span className="label">Fragen</span>
              <span className="value">{num(all.length)}</span>
              <span className="sub">in {num(new Set(all.map((q) => q.family)).size)} Fragengruppen · 8 Sachgebiete</span>
            </div>
            <div className="card kpi">
              <span className="label">Mit Abbildung</span>
              <span className="value">{num(all.filter((q) => q.image).length)}</span>
              <span className="sub">Bilder von Lichtern, Zeichen, Flaggen …</span>
            </div>
            <div className="card kpi">
              <span className="label">Schon beantwortet</span>
              <span className="value">{num(answeredQuestions)}</span>
              <span className="sub">{pct(answeredQuestions / Math.max(1, all.length))} % der Fragen</span>
            </div>
          </section>

          <section className="card pad stack gap-16" aria-label="Filter">
            <div className="chapter-chips" role="group" aria-label="Sachgebiet">
              <button type="button" className="pill" aria-pressed={!chapter} onClick={() => set('kapitel', null)}>
                Alle <span className="count">{num(chapterCount(null))}</span>
              </button>
              {CHAPTER_ORDER.map((id) => (
                <button key={id} type="button" className="pill" aria-pressed={chapter === id} onClick={() => set('kapitel', id)} title={names[id]}>
                  <span className="mono">{id}</span> {names[id]} <span className="count">{num(chapterCount(id))}</span>
                </button>
              ))}
            </div>
            <div className="row wrap gap-12" style={{ alignItems: 'center' }}>
              <label className="search-box">
                <IconSearch size={16} />
                <input className="input" type="search" placeholder="Suchen: Text oder Nummer (z. B. D0102)" value={text}
                  onChange={(e) => set('q', e.target.value)} aria-label="Fragen durchsuchen" />
              </label>
              <div className="segmented" role="group" aria-label="Lernstand">
                {STATE_FILTERS.map((f) => (
                  <button key={f.id} type="button" aria-pressed={state === f.id} onClick={() => set('stand', f.id === 'all' ? null : f.id)}>
                    {f.id !== 'all' && <span className={'state-dot ' + f.id} aria-hidden="true" />}{f.label} <span className="count">{num(stateCount(f.id))}</span>
                  </button>
                ))}
              </div>
              <label className="row gap-8 small muted">
                Sortierung
                <select className="input" style={{ height: 36 }} value={sort} onChange={(e) => set('sort', e.target.value === 'catalogue' ? null : e.target.value)}>
                  {SORTS.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                </select>
              </label>
            </div>
            <div className="stack gap-8">
              <ProgressBar c={progress} />
              <div className="row wrap between gap-12">
                <ProgressLegend c={progress} />
                <span className="tiny muted">Lernstand je Fragengruppe – Varianten einer Frage teilen ihn.</span>
              </div>
            </div>
          </section>

          <section className="card pad stack gap-4" aria-label="Fragen">
            <div className="row between gap-12" style={{ marginBottom: 6 }}>
              <span className="small muted">{num(filtered.length)} {filtered.length === 1 ? 'Frage' : 'Fragen'}</span>
              {sort !== 'catalogue' && <span className="tiny muted">{sort === 'recent' ? 'Nur beantwortete Fragen' : 'Nur Fragen mit Fehlern'}</span>}
            </div>
            {filtered.length === 0 && <p className="muted" style={{ padding: '24px 0', textAlign: 'center' }}>Keine Fragen für diese Auswahl.</p>}
            <ol className="q-list">
              {filtered.slice(0, limit).map((q, i) => {
                const prev = filtered[i - 1];
                const heading = sort === 'catalogue' && !chapter && (!prev || prev.chapter !== q.chapter);
                return (
                  <li key={q.id}>
                    {heading && <h2 className="q-group">{q.chapter} · {names[q.chapter]}</h2>}
                    <QuestionRow q={q} back={location.search} />
                  </li>
                );
              })}
            </ol>
            {filtered.length > limit && (
              <button type="button" className="btn btn-secondary" style={{ alignSelf: 'center', marginTop: 12 }} onClick={() => setLimit(limit + PAGE)}>
                Weitere {Math.min(PAGE, filtered.length - limit)} anzeigen <span className="muted" style={{ fontWeight: 400 }}>({num(filtered.length - limit)} übrig)</span>
              </button>
            )}
          </section>
        </>
      )}
    </>
  );
}

function QuestionRow({ q, back }: { q: CatalogueItem; back: string }) {
  return (
    <Link to={`/fragen/${q.id}`} state={{ back }} className="q-row">
      <span className={'state-dot ' + q.state} title={`Fragengruppe: ${STATE_LABEL[q.state]}`} aria-label={STATE_LABEL[q.state]} />
      <span className="mono q-id">{q.id}</span>
      <span className="q-text">
        {q.question}
        {q.image && <span className="q-tag">Abb.</span>}
        {!q.playable && <span className="q-tag warn">ausgeschlossen</span>}
      </span>
      <span className="q-meta mono">
        {q.answers ? <>{q.correct}/{q.answers} <span className="muted">richtig</span></> : <span className="muted">–</span>}
      </span>
    </Link>
  );
}

// ---------------------------------------------------------------------- detail

export function QuestionPage() {
  const { id = '' } = useParams();
  const location = useLocation();
  const back = (location.state as { back?: string } | null)?.back ?? '';
  const q = useQuery({ queryKey: ['question', id], queryFn: () => api.question(id), refetchOnMount: 'always' });

  return (
    <>
      <div className="row wrap between gap-12 q-nav">
        <Link to={`/fragen${back}`} className="row gap-8 small back-link"><IconBack size={14} /> Fragenkatalog</Link>
        <Stepper id={id} back={back} />
      </div>
      {q.isError && <p role="alert" className="banner warn">Frage {id} nicht gefunden.</p>}
      {q.data && <QuestionView d={q.data} back={back} />}
    </>
  );
}

/** Previous/next through the list the question was opened from (its filters ride along in `back`); ← → too. */
function Stepper({ id, back }: { id: string; back: string }) {
  const navigate = useNavigate();
  const cat = useQuery({ queryKey: ['questions'], queryFn: api.questions });
  const list = useMemo(
    () => filterCatalogue(cat.data?.questions ?? [], readFilters(new URLSearchParams(back))),
    [cat.data, back],
  );
  const i = list.findIndex((q) => q.id === id);
  const prev = i > 0 ? list[i - 1] : null;
  const next = i >= 0 && i < list.length - 1 ? list[i + 1] : null;
  // replace: stepping through the list shouldn't pile up history – browser back returns to the catalogue.
  const go = (to: CatalogueItem | null) => { if (to) navigate(`/fragen/${to.id}`, { state: { back }, replace: true }); };

  const keys = useRef({ prev, next, go });
  keys.current = { prev, next, go };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || isTypingTarget(e.target)) return;
      const k = keys.current;
      if (e.key === 'ArrowLeft' && k.prev) { e.preventDefault(); k.go(k.prev); }
      if (e.key === 'ArrowRight' && k.next) { e.preventDefault(); k.go(k.next); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [id]);

  if (i < 0) return null; // opened from elsewhere (e.g. a variant outside the current filter)
  return (
    <div className="row gap-8" style={{ alignItems: 'center' }} aria-label="Blättern">
      <span className="tiny muted" title="Tastatur: ← →">
        <span className="kbd">←</span> <span className="kbd">→</span> · {num(i + 1)} / {num(list.length)}
      </span>
      <button type="button" className="btn btn-ghost" disabled={!prev} onClick={() => go(prev)} title={prev ? `Vorherige: ${prev.id}` : undefined}>
        <IconBack size={14} /> Vorherige
      </button>
      <button type="button" className="btn btn-ghost" disabled={!next} onClick={() => go(next)} title={next ? `Nächste: ${next.id}` : undefined}>
        Nächste <IconNext size={14} />
      </button>
    </div>
  );
}

function QuestionView({ d, back }: { d: QuestionDetail; back: string }) {
  const q = d.question;
  const correct = q.correct;
  // OptionList expects the public question shape; the detail carries the key alongside.
  const pq = { ...q, options: q.options.map(({ key, text }) => ({ key, text })) };
  const wrongCount = d.history.filter((h) => !h.correct).length;

  return (
    <div className="stack gap-24">
      <header className="stack gap-12">
        <span className="kicker">{q.chapter} · {q.chapterName} · <span className="mono">{q.id}</span> · S. {q.page}</span>
        <h1 className="question-text">{q.question}</h1>
      </header>

      {q.notes.length > 0 && (
        <div className={'banner ' + (q.playable ? 'info' : 'warn')}>
          <span className="row gap-8" style={{ alignItems: 'flex-start' }}>
            <IconInfo size={16} />
            <span>{!q.playable && <strong>Aus Prüfung und Üben ausgeschlossen. </strong>}{q.notes.join(' ')}</span>
          </span>
        </div>
      )}

      <div className="q-detail">
        <section className="card pad stack gap-16" aria-label="Antworten">
          <QuestionFigure q={pq} />
          <div className="review-options"><OptionList q={pq} selected={correct} correct={correct} /></div>
          <span className="small muted">Richtig: {correct.map((k) => `${k})`).join(' ')}</span>
          <LightsLink q={pq} correct={correct} />
        </section>

        <aside className="card pad stack gap-16" aria-label="Lernstand">
          <h2 className="section-title">Lernstand</h2>
          <div className="row gap-12" style={{ alignItems: 'center' }}>
            <span className={'state-dot big ' + d.card.state} aria-hidden="true" />
            <span style={{ fontWeight: 600, fontSize: 17 }}>{stateText(d.card.state)}</span>
          </div>
          <dl className="facts">
            <dt>Lernstufe</dt>
            <dd><span className="level-dots" aria-label={`Stufe ${d.card.level} von 5`}>{[1, 2, 3, 4, 5].map((l) => <span key={l} className={l <= d.card.level ? 'on' : ''} />)}</span></dd>
            <dt>Wiederholung</dt>
            <dd>{d.card.due ? (d.card.isDue ? 'fällig' : inDays(daysUntil(d.card.due))) : '–'}</dd>
            <dt>Beantwortet</dt>
            <dd>{d.card.seen ? `${d.card.seen}× · ${d.card.correct} richtig · ${d.card.wrong} falsch` : 'noch nie'}</dd>
            {d.card.lastConfidence && <><dt>Einschätzung</dt><dd>zuletzt {CONF_LABEL[d.card.lastConfidence]}</dd></>}
          </dl>
          {(d.variants.length > 0) && (
            <p className="tiny muted">Lernstand gilt für die ganze Fragengruppe ({d.variants.length + 1} Varianten).</p>
          )}
        </aside>
      </div>

      <section className="card pad stack gap-12" aria-labelledby="hist">
        <div className="row wrap between gap-12">
          <h2 id="hist" className="section-title">Verlauf</h2>
          {d.history.length > 0 && <span className="small muted">{d.history.length}× beantwortet · {wrongCount} falsch</span>}
        </div>
        {d.history.length === 0 ? (
          <p className="small muted">Diese Fragengruppe wurde noch nicht beantwortet.</p>
        ) : (
          <div className="scroll-x">
            <table className="table" style={{ minWidth: 640 }}>
              <thead>
                <tr>
                  <th scope="col">Wann</th>
                  <th scope="col">Wo</th>
                  <th scope="col">Angekreuzt</th>
                  <th scope="col">Ergebnis</th>
                  <th scope="col">Einschätzung</th>
                </tr>
              </thead>
              <tbody>
                {d.history.map((h, i) => (
                  <tr key={i}>
                    <td className="small">{longDate(h.ts)}</td>
                    <td className="small">
                      {h.source === 'exam' && h.examId ? <Link to={`/pruefung/${h.examId}/ergebnis`}>Probeprüfung</Link> : 'Üben'}
                      {h.qid !== q.id && <> · <Link to={`/fragen/${h.qid}`} state={{ back }} className="mono">{h.qid}</Link></>}
                    </td>
                    <td><Ticked selected={h.selected} correct={h.qid === q.id ? correct : null} /></td>
                    <td>
                      <span className={'result-chip ' + (h.correct ? 'ok' : 'bad')}>
                        {h.correct ? 'Richtig' : h.selected && h.qid === q.id ? errorSummary(h.selected, correct) : 'Falsch'}
                      </span>
                    </td>
                    <td className="small muted">{h.confidence ? CONF_LABEL[h.confidence] : '–'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {d.history.some((h) => h.selected === null) && (
          <p className="tiny muted">Bei älteren Übungsantworten wurde nur richtig/falsch gespeichert, nicht die angekreuzten Antworten.</p>
        )}
      </section>

      {(d.variants.length > 0 || d.similar.length > 0) && (
        <div className="q-detail even">
          {d.variants.length > 0 && (
            <BriefList title="Varianten" hint="Dieselbe Frage anders formuliert – gleicher Lernstand." items={d.variants} back={back} />
          )}
          {d.similar.length > 0 && (
            <BriefList title="Ähnliche Fragen" hint="Werden nach einem Fehler gemeinsam wiederholt." items={d.similar} back={back} />
          )}
        </div>
      )}
    </div>
  );
}

function BriefList({ title, hint, items, back }: { title: string; hint: string; items: QuestionDetail['variants']; back: string }) {
  return (
    <section className="card pad stack gap-8">
      <h2 className="section-title">{title}</h2>
      <p className="tiny muted">{hint}</p>
      <div className="stack">
        {items.map((v) => (
          <Link key={v.id} to={`/fragen/${v.id}`} state={{ back }} className="q-row compact">
            <span className="mono q-id">{v.id}</span>
            <span className="q-text">{v.question}{!v.playable && <span className="q-tag warn">ausgeschlossen</span>}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}

/** Ticked letters, coloured against the key when it belongs to this question. */
function Ticked({ selected, correct }: { selected: OptionKey[] | null; correct: OptionKey[] | null }) {
  if (selected === null) return <span className="small muted">–</span>;
  if (selected.length === 0) return <span className="small muted">nichts</span>;
  return (
    <span className="row gap-4">
      {selected.map((k) => (
        <span key={k} className={'tick ' + (correct ? (correct.includes(k) ? 'ok' : 'bad') : '')}>{LETTERS['abcd'.indexOf(k)]}</span>
      ))}
    </span>
  );
}

function stateText(s: FamilyState): string {
  return { new: 'Neu – noch nie beantwortet', wrong: 'Zuletzt falsch', right: 'Zuletzt richtig', sure: 'Sicher' }[s];
}

function daysUntil(iso: string): number {
  const today = new Date(); today.setHours(0, 0, 0, 0);
  return Math.round((new Date(iso + 'T00:00:00').getTime() - today.getTime()) / 86_400_000);
}
