import { useTranslations } from '../lib/settingsContext';

interface FormatBadgeProps {
  format: string;
  confidence: 'high' | 'medium' | 'low';
  isManual: boolean;
  onClick?: () => void;
}

/** The format's name in the user's language ("Format A" meant nothing to anyone). */
export function formatLabel(format: string, t: ReturnType<typeof useTranslations>): string {
  const labels: Record<string, string> = {
    auto: t.fmtAuto,
    format_a: t.fmtFormatA,
    website_paste: t.fmtWebsitePaste,
    ug_html: 'Ultimate Guitar HTML',
    tab4u_html: 'Tab4u HTML',
    chordpro: 'ChordPro',
    bar_notation: t.fmtBarNotation,
  };
  return labels[format] ?? t.fmtUnknown;
}


export function FormatBadge({ format, confidence, isManual, onClick }: FormatBadgeProps) {
  const t = useTranslations();
  const label = formatLabel(format, t);
  const confidenceText = { high: t.fmtSure, medium: t.fmtLikely, low: t.fmtUnsure };

  return (
    <button
      type="button"
      onClick={onClick}
      className="ui-btn"
      style={{ minHeight: '2rem', fontSize: '0.8125rem' }}
    >
      <span style={{ color: 'var(--color-neutral)' }}>{isManual ? t.fmtManual : t.fmtDetected}</span>
      <span>{label}</span>
      {!isManual && (
        <span style={{ color: 'var(--color-neutral)' }}>({confidenceText[confidence]})</span>
      )}
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><path d="m6 9 6 6 6-6" /></svg>
    </button>
  );
}
