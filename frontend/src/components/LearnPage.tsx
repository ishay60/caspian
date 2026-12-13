import { useEffect, useRef, useState } from 'react';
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
        {LEARN_TOPICS.map(topic => (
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

function Topic({ topic }: { topic: LearnTopic }) {
  const { t, language } = useSettings();
  const [playing, setPlaying] = useState<number | null>(null);
  const timers = useRef<number[]>([]);
  const color = topic.fn ? FUNCTION_VAR[topic.fn] : 'var(--color-text)';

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
      <h2 className="text-2xl font-semibold flex items-center gap-2" style={{ color }}>
        {topic.fn && <span aria-hidden className="inline-block h-3 w-5 rounded-[2px]" style={{ backgroundColor: color }} />}
        {topic.title[language]}
        {topic.fn && <FunctionMark fn={topic.fn} size={11} color={color} />}
      </h2>
      <p className="mt-2 leading-relaxed" style={{ color: 'var(--color-text)' }}>{topic.text[language]}</p>
      <figure className="mt-3 m-0 rounded-[12px] border px-4 py-3" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
        <figcaption className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>{topic.exampleLabel[language]}</figcaption>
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
      <p className="mt-2 text-sm">
        {t.learnSource}:{' '}
        <a href={topic.source.url} target="_blank" rel="noopener noreferrer" className="underline" style={{ color: 'var(--color-text-secondary)' }}>
          {topic.source.label}
        </a>
      </p>
    </article>
  );
}
