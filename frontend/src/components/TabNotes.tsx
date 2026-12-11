import type { TabStaff } from '../types';
import { useSettings } from '../lib/settingsContext';

const STANDARD = ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'];

/**
 * The paste's tab staves, shown as written: plain monospace text, read-only.
 * The notes Caspian reads from them feed the analysis (chord names, keys)
 * and are not listed here. Prototype.
 */
export function TabNotes({ tabs, chordsFromTab }: { tabs: TabStaff[]; chordsFromTab?: boolean }) {
  const { t } = useSettings();
  if (tabs.length === 0) return null;
  return (
    <section className="mt-8" aria-label={t.tabNotes} data-testid="tab-notes">
      <h2 className="text-base font-semibold">{t.tabNotes}</h2>
      {chordsFromTab && (
        <p className="text-xs mb-2" style={{ color: 'var(--color-neutral)' }}>{t.chordsFromTab}</p>
      )}
      <div className="space-y-3">
        {tabs.map((staff, si) => {
          const standard = staff.tuning.join() === STANDARD.join();
          return (
            <div key={si} dir="ltr">
              {(!standard || staff.repeat > 1) && (
                <p className="text-xs mb-1" style={{ color: 'var(--color-text-secondary)' }}>
                  {!standard && <>{t.tabTuning}: {staff.tuning.join(' ')} </>}
                  {staff.repeat > 1 && <>{!standard && '· '}{t.tabRepeat} ×{staff.repeat}</>}
                </p>
              )}
              <pre
                className="text-xs leading-snug overflow-x-auto p-2 rounded-[var(--radius-md)]"
                style={{
                  background: 'var(--color-surface-2)', color: 'var(--color-text)',
                  fontFamily: 'ui-monospace, Menlo, Consolas, monospace', fontVariantLigatures: 'none',
                }}
                data-testid="tab-staff"
              >{(staff.lines ?? []).join('\n')}</pre>
              {staff.melody_fit && staff.melody_fit.notes > 0 && (
                <p dir="auto" className="text-xs mt-1" style={{ color: 'var(--color-text-secondary)' }} data-testid="melody-fit">
                  {t.melodyFit
                    .replace('{inKey}', String(staff.melody_fit.in_key))
                    .replace('{notes}', String(staff.melody_fit.notes))
                    .replace('{tones}', String(staff.melody_fit.chord_tones))}
                  {staff.melody_fit.outside.length > 0 && (
                    <> {t.melodyOutside}: {staff.melody_fit.outside.join('; ')}</>
                  )}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
