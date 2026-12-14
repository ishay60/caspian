import { afterEach, describe, expect, it, vi } from 'vitest';
import { bookmarkletCode, isSite, looksLikeSheet, readSharedLaunch } from './sendToCaspian';

/** Run the bookmark as a browser would on the current page; return what it posts. */
function runBookmark(): { action: string; target: string; payload: Record<string, unknown> } {
  const code = decodeURI(bookmarkletCode('https://caspian.example').slice('javascript:'.length));
  let sent: { action: string; target: string; payload: Record<string, unknown> } | null = null;
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(function (this: HTMLFormElement) {
    const input = this.querySelector('input[name=payload]') as HTMLInputElement;
    sent = { action: this.action, target: this.target, payload: JSON.parse(input.value) };
  });
  new Function(code)();
  submit.mockRestore();
  if (!sent) throw new Error('nothing was sent');
  return sent;
}

function at(url: string) {
  window.history.replaceState(null, '', '/');
  Object.defineProperty(window, 'location', { configurable: true, value: new URL(url) });
}

const realLocation = window.location;
afterEach(() => {
  Object.defineProperty(window, 'location', { configurable: true, value: realLocation });
  document.body.innerHTML = '';
  delete (window as unknown as { UGAPP?: unknown }).UGAPP;
});

describe('Send to Caspian bookmark', () => {
  it('is a javascript: address with no raw # or spaces (so browsers keep all of it)', () => {
    const code = bookmarkletCode('https://caspian.fly.dev');
    expect(code.startsWith('javascript:')).toBe(true);
    expect(code).not.toMatch(/[ #\n]/);
    expect(decodeURI(code)).toContain("'https://caspian.fly.dev/api/send'");
  });

  it('sends only the song fields of an Ultimate Guitar page', () => {
    at('https://tabs.ultimate-guitar.com/tab/someone/song-chords-1');
    (window as unknown as { UGAPP: unknown }).UGAPP = { store: { page: { data: {
      tab: { song_name: 'Song', artist_name: 'Someone', tonality_name: 'F', user_id: 99 },
      tab_view: {
        wiki_tab: { content: '[ch]F[/ch] words' },
        meta: { capo: 3, tuning: { value: 'E A D G B E' } },
        versions: [{ tonality_name: 'G', other: 'x' }],
        comments: ['a lot of other page data'],
      },
      recommended_tabs: ['not sent'],
    } } } };
    const sent = runBookmark();
    expect(sent.action).toBe('https://caspian.example/api/send');
    expect(sent.target).toBe('_blank');
    expect(sent.payload).toEqual({
      v: 1, url: 'https://tabs.ultimate-guitar.com/tab/someone/song-chords-1', title: '',
      site: 'ug',
      data: {
        tab: { song_name: 'Song', artist_name: 'Someone', tonality_name: 'F' },
        tab_view: { wiki_tab: { content: '[ch]F[/ch] words' }, meta: { capo: 3, tuning: { value: 'E A D G B E' } },
          versions: [{ tonality_name: 'G' }] },
      },
    });
  });

  it('falls back to the page text when UG has no song data', () => {
    at('https://tabs.ultimate-guitar.com/tab/x');
    document.body.innerHTML = '<pre>Am  F\nwords</pre>';
    const sent = runBookmark();
    expect(sent.payload.site).toBe('page');
    expect(String(sent.payload.text)).toContain('Am');
  });

  it('sends the song table and title of a Tab4u page', () => {
    at('https://www.tab4u.com/tabs/songs/1_x.html');
    document.body.innerHTML = '<h1>אקורדים לשיר</h1><div id="songContentTPL"><table><tr><td class="chords">Am</td></tr></table></div><div>ads</div>';
    const sent = runBookmark();
    expect(sent.payload.site).toBe('tab4u');
    expect(sent.payload.html).toBe('<h1>אקורדים לשיר</h1><div id="songContentTPL"><table><tbody><tr><td class="chords">Am</td></tr></tbody></table></div>');
  });

  it('sends the longest <pre> of any other chord site', () => {
    at('https://chords.example/song');
    document.body.innerHTML = '<pre>short</pre><pre>C  G\nlonger text here</pre>';
    expect(runBookmark().payload).toMatchObject({ site: 'page', text: 'C  G\nlonger text here' });
  });
});

describe('share sheet launch', () => {
  it('is nothing without share fields', () => {
    expect(readSharedLaunch('?x=1')).toBeNull();
  });
  it('finds the link Chrome puts in the text', () => {
    expect(readSharedLaunch('?share_title=T&share_text=' + encodeURIComponent('Song https://www.tab4u.com/tabs/songs/1.html')))
      .toEqual({ url: 'https://www.tab4u.com/tabs/songs/1.html', text: 'Song' });
  });
  it('keeps shared chords as text', () => {
    const s = readSharedLaunch('?share_text=' + encodeURIComponent('Am F\nwords'))!;
    expect(looksLikeSheet(s.text)).toBe(true);
    expect(looksLikeSheet('Hey Jude chords')).toBe(false);
  });
  it('tells sites apart by host only', () => {
    expect(isSite('https://tabs.ultimate-guitar.com/x', 'ultimate-guitar.com')).toBe(true);
    expect(isSite('https://evil.example/ultimate-guitar.com', 'ultimate-guitar.com')).toBe(false);
    expect(isSite('nonsense', 'tab4u.com')).toBe(false);
  });
});
