import { useTranslations } from '../lib/settingsContext';

interface FormatBadgeProps {
  format: string;
  confidence: 'high' | 'medium' | 'low';
  isManual: boolean;
  onClick?: () => void;
}

const formatLabels: Record<string, string> = {
  format_a: 'Format A',
  website_paste: 'Website paste',
  ug_html: 'Ultimate Guitar HTML',
  tab4u_html: 'Tab4u HTML',
  chordpro: 'ChordPro',
  bar_notation: 'Bar notation',
  unknown: 'Unknown format',
};


export function FormatBadge({ format, confidence, isManual, onClick }: FormatBadgeProps) {
  const t = useTranslations();
  const label = formatLabels[format] || formatLabels.unknown;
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
