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

const confidenceText: Record<FormatBadgeProps['confidence'], string> = {
  high: 'sure',
  medium: 'likely',
  low: 'unsure',
};

export function FormatBadge({ format, confidence, isManual, onClick }: FormatBadgeProps) {
  const label = formatLabels[format] || formatLabels.unknown;

  return (
    <button
      type="button"
      onClick={onClick}
      className="ui-btn"
      style={{ minHeight: '2rem', fontSize: '0.8125rem' }}
      aria-label={`${isManual ? 'Manually selected' : 'Auto-detected'} format: ${label}`}
    >
      <span style={{ color: 'var(--color-neutral)' }}>{isManual ? 'Format' : 'Detected'}</span>
      <span>{label}</span>
      {!isManual && (
        <span style={{ color: 'var(--color-neutral)' }}>({confidenceText[confidence]})</span>
      )}
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><path d="m6 9 6 6 6-6" /></svg>
    </button>
  );
}
