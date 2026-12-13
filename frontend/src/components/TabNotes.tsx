import { lazy, Suspense, useState } from 'react';
import type { TabStaff } from '../types';
import { useSettings } from '../lib/settingsContext';

// The player and its library load only when someone opens it.
const TabPlayer = lazy(() => import('./TabPlayer'));

const STANDARD = ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'];

/**
 * The paste's tab staves, shown as written: plain monospace text, read-only.
 * The notes Caspian reads from them feed the analysis (chord names, keys)
 * and are not listed here. Prototype.
 */
export function TabNotes({ tabs, chordsFromTab, inline = false, onEditStaff }: {
  tabs: TabStaff[];
  chordsFromTab?: boolean;
  /** Inside a section of the song: no heading of its own. */
  inline?: boolean;
  /** Put an edited staff back into the song's text and analyze it again. */
  onEditStaff?: (lines: string[], text: string) => void;
}) {
  const { t } = useSettings();
  const [player, setPlayer] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [draft, setDraft] = useState('');
  if (tabs.length === 0) return null;
  return (
    <section className={inline ? 'mt-2' : 'mt-8'} aria-label={t.tabNotes} data-testid="tab-notes">
      <div className="flex items-center gap-3">
        {!inline && <h2 className="text-base font-semibold">{t.tabNotes}</h2>}
        <button
          type="button" className="text-xs underline min-h-8 px-1 -mx-1" onClick={() => setPlayer(p => !p)}
          data-testid="tab-player-toggle"
        >{player ? t.tabShowText : t.tabShowPlayer}</button>
      </div>
      {chordsFromTab && (
        <p className="text-xs mb-2" style={{ color: 'var(--color-neutral)' }}>{t.chordsFromTab}</p>
      )}
      {player && (
        <Suspense fallback={<p className="text-xs">{t.tabLoading}</p>}>
          <TabPlayer tabs={tabs} />
        </Suspense>
      )}
      <div className="space-y-3" hidden={player}>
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
              {editing === si ? (
                <div className="space-y-2" data-testid="tab-staff-editor">
                  <p dir="auto" className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>{t.tabEditHelp}</p>
                  <textarea
                    value={draft} onChange={e => setDraft(e.target.value)} spellCheck={false} wrap="off"
                    rows={Math.max(4, draft.split('\n').length + 1)} aria-label={t.tabEdit}
                    className="w-full text-xs leading-snug p-2 rounded-[var(--radius-md)] border"
                    style={{
                      background: 'var(--color-surface-2)', color: 'var(--color-text)', borderColor: 'var(--color-border)',
                      fontFamily: 'ui-monospace, Menlo, Consolas, monospace', fontVariantLigatures: 'none',
                      fontSize: '16px', // iOS zooms into smaller inputs
                    }}
                  />
                  <div className="flex gap-2">
                    <button type="button" className="ui-btn" data-testid="tab-edit-apply"
                      onClick={() => { onEditStaff?.(staff.lines ?? [], draft); setEditing(null); }}>{t.tabEditApply}</button>
                    <button type="button" className="ui-btn ui-btn-quiet" onClick={() => setEditing(null)}>{t.tabEditCancel}</button>
                  </div>
                </div>
              ) : (<>
              <pre
                className="text-xs leading-snug overflow-x-auto p-2 rounded-[var(--radius-md)]"
                style={{
                  background: 'var(--color-surface-2)', color: 'var(--color-text)',
                  fontFamily: 'ui-monospace, Menlo, Consolas, monospace', fontVariantLigatures: 'none',
                }}
                data-testid="tab-staff"
              >{(staff.lines ?? []).join('\n')}</pre>
              {onEditStaff && (staff.lines?.length ?? 0) > 0 && (
                <button type="button" className="text-xs underline mt-1" data-testid="tab-edit"
                  onClick={() => { setDraft((staff.lines ?? []).join('\n')); setEditing(si); }}>{t.tabEdit}</button>
              )}
              </>)}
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
