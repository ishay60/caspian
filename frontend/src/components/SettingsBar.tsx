import { Settings2 } from 'lucide-react';
import { useSettings } from '../lib/settingsContext';
import { languages, type Language } from '../lib/i18n';
import { usePopover } from '../lib/usePopover';

/** Settings popover: language, theme, and keys for the AI narrative. */
export function SettingsBar() {
  const {
    theme, language, t, anthropicApiKey, openaiApiKey,
    setTheme, setLanguage, setAnthropicApiKey, setOpenaiApiKey,
  } = useSettings();
  const { open, setOpen, ref } = usePopover();

  const keyFields = [
    { id: 'anthropic', label: 'Anthropic', placeholder: 'sk-ant-…', value: anthropicApiKey, set: setAnthropicApiKey },
    { id: 'openai', label: 'OpenAI', placeholder: 'sk-…', value: openaiApiKey, set: setOpenaiApiKey },
  ];

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        className="ui-btn ui-btn-quiet ui-btn-square"
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={t.settings}
        title={t.settings}
        onClick={() => setOpen(o => !o)}
      >
        <Settings2 size={18} aria-hidden />
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={t.settings}
          className="pop absolute top-full mt-2 z-50 w-[min(20rem,calc(100vw-2rem))] p-4 space-y-5"
          style={{ insetInlineEnd: 0 }}
        >
          <div className="space-y-2">
            <div className="label" id="set-lang">{t.language}</div>
            <div className="seg w-full" role="group" aria-labelledby="set-lang">
              {languages.map(l => (
                <button
                  key={l.id}
                  type="button"
                  className="flex-1"
                  aria-pressed={language === l.id}
                  onClick={() => setLanguage(l.id as Language)}
                  lang={l.id}
                >
                  {l.native}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <div className="label" id="set-theme">{t.theme}</div>
            <div className="seg w-full" role="group" aria-labelledby="set-theme">
              {[
                { id: 'day', label: t.themeDay },
                { id: 'night', label: t.themeNight },
              ].map(th => (
                <button
                  key={th.id}
                  type="button"
                  className="flex-1"
                  aria-pressed={theme.id === th.id}
                  onClick={() => setTheme(th.id)}
                >
                  {th.label}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <div className="label">{t.apiKeys}</div>
            {keyFields.map(f => (
              <label key={f.id} className="flex items-center gap-2">
                <span className="w-20 shrink-0 text-sm" style={{ color: 'var(--color-text-secondary)' }}>{f.label}</span>
                <input
                  type="password"
                  className="field"
                  style={{ fontSize: '0.8125rem', padding: '0.4rem 0.6rem' }}
                  placeholder={f.placeholder}
                  value={f.value}
                  onChange={e => f.set(e.target.value)}
                  autoComplete="off"
                  dir="ltr"
                />
                {f.value && (
                  <button type="button" className="ui-btn ui-btn-quiet" style={{ minHeight: '2rem' }} onClick={() => f.set('')}>
                    {t.clear}
                  </button>
                )}
              </label>
            ))}
            <p className="text-xs leading-relaxed" style={{ color: 'var(--color-neutral)' }}>
              {t.apiKeysHelp}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
