import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useSettings } from '../lib/settingsContext';
import { FUNCTION_VAR } from '../lib/chordColor';
import { LEARN_TOPICS, chordSound, type LearnTopic } from '../lib/learnContent';
import { playChordsInTurn } from '../lib/playbackEngine';
import { FunctionMark } from './FunctionMark';

const SECONDS = 0.9;   // each example chord
const GAP = 0.15;      // playChordsInTurn's pause between chords

interface Props {
  /** The topic to open at ("borrowed"), from the link that opened the page. */
  focus?: string;
  /** Leave the page, back to the song or the start page. */
  onClose: () => void;
}

/** What each colour and term on the sheet means, with an example to hear. */
export function LearnPage({ focus, onClose }: Props) {
  const { t, language } = useSettings();

  useEffect(() => {
    const el = (focus && document.getElementById(`learn-${focus}`)) || document.getElementById('learn-title');
    el?.scrollIntoView?.({ block: 'start' });
  }, [focus]);

  return (
    <section aria-labelledby="learn-title" className="mx-auto max-w-[52rem] px-4 sm:px-6 pt-6 pb-16" data-testid="learn-page">
      <button type="button" onClick={onClose} className="text-sm underline cursor-pointer" style={{ color: 'var(--color-text-secondary)', background: 'none', border: 0, padding: 0 }}>{t.learnBack}</button>
      <h1 id="learn-title" className="display text-[2.6rem] sm:text-[3.4rem] mt-3 scroll-mt-20">{t.learnTitle}</h1>
      <p className="mt-2 text-base leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>{t.learnLead}</p>
      <nav aria-label={t.learnTitle} className="mt-5 flex flex-wrap gap-2">
        {LEARN_TOPICS.filter(topic => !topic.parent).map(topic => (
          <a key={topic.id} href={`#learn-${topic.id}`} className="ui-btn ui-btn-quiet text-sm"
             style={{ color: topic.fn ? FUNCTION_VAR[topic.fn] : undefined }}>
            {topic.title[language]}
          </a>
        ))}
      </nav>
      <div className="mt-8 space-y-10">
        {LEARN_TOPICS.map(topic => <Topic key={topic.id} topic={topic} />)}
      </div>
    </section>
  );
}

/** Runs of chord names and numerals ("E F Dm", "bVII – IV – I") inside Hebrew,
 * isolated left to right so the bidi algorithm doesn't reorder them. */
const LATIN_RUN = /[A-Za-z0-9#°][A-Za-z0-9#° ,–/-]*[A-Za-z0-9#°]|[A-Za-z0-9#°]/g;
function isolateLatin(text: string) {
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(LATIN_RUN)) {
    if (m.index! > last) out.push(text.slice(last, m.index));
    // A short run stays on one line: "II – IV – I" split over two lines reads backwards.
    out.push(<bdi key={m.index} dir="ltr" style={m[0].length <= 24 ? { whiteSpace: 'nowrap' } : undefined}>{m[0]}</bdi>);
    last = m.index! + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

function Topic({ topic }: { topic: LearnTopic }) {
  const { t, language } = useSettings();
  const [playing, setPlaying] = useState<number | null>(null);
  const timers = useRef<number[]>([]);
  const color = topic.fn ? FUNCTION_VAR[topic.fn] : 'var(--color-text)';
  const children = LEARN_TOPICS.filter(c => c.parent === topic.id);

  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const play = () => {
    timers.current.forEach(clearTimeout);
    playChordsInTurn(topic.example.map(chordSound), SECONDS);
    timers.current = topic.example.map((_, i) =>
      window.setTimeout(() => setPlaying(i), (0.05 + i * (SECONDS + GAP)) * 1000));
    timers.current.push(window.setTimeout(() => setPlaying(null),
      (0.05 + topic.example.length * (SECONDS + GAP)) * 1000));
  };

  return (
    <article id={`learn-${topic.id}`} data-testid={`learn-${topic.id}`} className="scroll-mt-20">
      <h2 className={`${topic.parent ? 'text-xl' : 'text-2xl'} font-semibold flex items-center gap-2`} style={{ color }}>
        {topic.fn && <span aria-hidden className="inline-block h-3 w-5 rounded-[2px]" style={{ backgroundColor: color }} />}
        {topic.title[language]}
        {topic.fn && <FunctionMark fn={topic.fn} size={11} color={color} />}
      </h2>
      <p className="mt-2 leading-relaxed" style={{ color: 'var(--color-text)' }}>
        {language === 'he' ? isolateLatin(topic.text.he) : topic.text.en}
      </p>
      {children.length > 0 && (
        <nav aria-label={topic.title[language]} className="mt-3 flex flex-wrap gap-2" data-testid={`learn-children-${topic.id}`}>
          {children.map(c => (
            <a key={c.id} href={`#learn-${c.id}`} className="ui-btn ui-btn-quiet text-sm">{c.title[language]}</a>
          ))}
        </nav>
      )}
      {topic.scale && (
        <p className="mt-2 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t.learnScale}: <bdi dir="ltr" className="tabular font-medium" style={{ color: 'var(--color-text)' }}>{topic.scale}</bdi>
        </p>
      )}
      <figure className="mt-3 m-0 rounded-[12px] border px-4 py-3" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
        <figcaption className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {language === 'he' ? isolateLatin(topic.exampleLabel.he) : topic.exampleLabel.en}
        </figcaption>
        <div className="mt-2 flex flex-wrap items-center gap-2" dir="ltr">
          {topic.example.map((c, i) => (
            <span key={i} className="tabular rounded-[8px] px-2.5 py-1 font-semibold border"
                  style={{
                    color,
                    borderColor: playing === i ? color : 'var(--color-border)',
                    backgroundColor: playing === i ? 'var(--color-surface-2)' : undefined,
                  }}>
              {c.replace('mmaj7', 'm(maj7)')}
            </span>
          ))}
          <button type="button" className="ui-btn ui-btn-quiet" onClick={play} data-testid={`learn-play-${topic.id}`}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden><path d="M8 5v14l11-7z" /></svg>
            {t.learnPlay}
          </button>
        </div>
      </figure>
      {topic.songs && topic.songs.length > 0 && (
        <div className="mt-3">
          <h3 className="text-sm font-semibold">{t.learnSongs}</h3>
          <ul className="m-0 mt-1 ps-5 list-disc text-sm space-y-0.5" data-testid={`learn-songs-${topic.id}`}>
            {topic.songs.map(song => (
              <li key={song.name}>
                <a href={song.url} target="_blank" rel="noopener noreferrer" className="underline" style={{ color: 'var(--color-text)' }}>
                  <bdi>{song.name}</bdi>
                </a>
                {song.note && <span style={{ color: 'var(--color-text-secondary)' }}>{' · '}<bdi>{language === 'he' ? isolateLatin(song.note.he) : song.note.en}</bdi></span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-2 text-sm">
        {t.learnSource}:{' '}
        <a href={topic.source.url} target="_blank" rel="noopener noreferrer" className="underline" style={{ color: 'var(--color-text-secondary)' }}>
          {topic.source.label}
        </a>
      </p>
    </article>
  );
}
