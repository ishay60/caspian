import { useEffect, useRef, useState } from 'react';
import { useSettings } from '../lib/settingsContext';
import { bookmarkletCode } from '../lib/sendToCaspian';

interface Props {
  onClose: () => void;
}

/** How to install the "Send to Caspian" bookmark, on a computer and on phones. */
export function SendToCaspianPage({ onClose }: Props) {
  const { t } = useSettings();
  const code = bookmarkletCode(window.location.origin);
  const linkRef = useRef<HTMLAnchorElement>(null);
  const [copied, setCopied] = useState(false);

  // React refuses javascript: links in href, so the bookmark's address is set here.
  useEffect(() => {
    linkRef.current?.setAttribute('href', code);
  }, [code]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
    } catch {
      // No clipboard permission: select the text so the user can copy it.
      const box = document.getElementById('send-code') as HTMLTextAreaElement | null;
      box?.select();
    }
  }

  const steps = (text: string) => (
    <ol className="mt-2 list-decimal ps-5 space-y-1.5 text-base leading-relaxed">
      {text.split('\n').map(s => <li key={s}>{s}</li>)}
    </ol>
  );

  return (
    <section aria-labelledby="send-title" className="mx-auto max-w-[52rem] px-4 sm:px-6 pt-6 pb-16" data-testid="send-page">
      <button type="button" onClick={onClose} className="text-sm underline cursor-pointer" style={{ color: 'var(--color-text-secondary)', background: 'none', border: 0, padding: 0 }}>{t.sendClose}</button>
      <h1 id="send-title" className="display text-[2.6rem] sm:text-[3.4rem] mt-3">{t.sendTitle}</h1>
      <p className="mt-2 text-base leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>{t.sendIntro}</p>

      <h2 className="mt-8 text-lg font-semibold">{t.sendDesktopTitle}</h2>
      {steps(t.sendDesktopSteps)}
      <p className="mt-4">
        <a
          ref={linkRef}
          className="ui-btn no-underline"
          data-testid="send-bookmarklet"
          onClick={e => e.preventDefault()}
          style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-on-accent, #fff)', cursor: 'grab' }}
        >
          {t.sendButton}
        </a>
      </p>

      <h2 className="mt-8 text-lg font-semibold">{t.sendIphoneTitle}</h2>
      {steps(t.sendIphoneSteps)}

      <h2 className="mt-8 text-lg font-semibold">{t.sendAndroidTitle}</h2>
      {steps(t.sendAndroidSteps)}
      <p className="mt-3 text-base leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>{t.sendAndroidShare}</p>

      <div className="mt-8">
        <button type="button" className="ui-btn" onClick={() => void copy()} data-testid="send-copy">
          {copied ? t.sendCopied : t.sendCopy}
        </button>
        <textarea
          id="send-code"
          readOnly
          dir="ltr"
          value={code}
          aria-label={t.sendButton}
          className="mt-3 w-full h-24 text-xs font-mono rounded-[var(--radius-xl)] border p-2"
          style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)', color: 'var(--color-text)' }}
          onFocus={e => e.currentTarget.select()}
        />
      </div>
    </section>
  );
}
