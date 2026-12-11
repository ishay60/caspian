import type { TabStaff } from '../types';
import { useSettings } from '../lib/settingsContext';

const STANDARD = ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'];

/** The paste's tab staves read as notes: chords from stacked notes, the top note's degree. Prototype. */
export function TabNotes({ tabs, chordsFromTab }: { tabs: TabStaff[]; chordsFromTab?: boolean }) {
  const { t } = useSettings();
  if (tabs.length === 0) return null;
  return (
    <section className="mt-8" aria-label={t.tabNotes} data-testid="tab-notes">
      <h2 className="text-base font-semibold">{t.tabNotes}</h2>
      <p className="text-xs mb-3" style={{ color: 'var(--color-neutral)' }}>
        {chordsFromTab && <>{t.chordsFromTab} </>}{t.tabPrototype}
      </p>
      <div className="space-y-4">
        {tabs.map((staff, si) => {
          const bars = Array.from({ length: staff.bars }, (_, b) => staff.events.filter(e => e.bar === b));
          const standard = staff.tuning.join() === STANDARD.join();
          return (
            <div key={si} dir="ltr">
              {(!standard || staff.repeat > 1) && (
                <p className="text-xs mb-1" style={{ color: 'var(--color-text-secondary)' }}>
                  {!standard && <>{t.tabTuning}: {staff.tuning.join(' ')} </>}
                  {staff.repeat > 1 && <>{!standard && '· '}{t.tabRepeat} ×{staff.repeat}</>}
                </p>
              )}
              <div className="flex flex-wrap gap-y-2">
                {bars.map((events, b) => (
                  <div key={b} className="flex gap-1 pe-2 me-2" style={{ borderInlineEnd: '1px solid var(--color-border)' }}>
                    {events.map((e, ei) => (
                      <div
                        key={ei}
                        className="text-center rounded-[var(--radius-md)] px-1.5 py-0.5 min-w-[2.25rem]"
                        title={`${e.notes.join(' ')} (${e.frets.join(' ')})${e.techniques?.length ? ` · ${e.techniques.join(', ')}` : ''}`}
                      >
                        <span className="block text-sm font-semibold leading-tight" style={{ color: 'var(--color-text)' }}>
                          {e.chord ?? e.melody}
                        </span>
                        <span className="block text-[0.7rem] leading-tight" style={{ color: 'var(--color-neutral)' }}>
                          {e.chord ? `${e.melody} · ${e.degree ?? ''}` : e.degree}
                        </span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
