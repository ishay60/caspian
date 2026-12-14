/**
 * "Send to Caspian": a bookmark the user taps on a song page in their own
 * browser. It reads the song from the page the browser already shows and
 * posts it to Caspian, which never fetches the page itself (Ultimate Guitar
 * refuses Caspian's server; its terms, 5.4-5.5, limit automated access:
 * https://www.ultimate-guitar.com/about/tos.htm).
 *
 * - Ultimate Guitar keeps the song in window.UGAPP.store.page.data once the
 *   page has loaded (checked on a live chords page, 14 Dec 2026). Only the
 *   fields Caspian reads are sent.
 * - Tab4u: the song's table (#songContentTPL) and its title (h1).
 * - Any other page: the selected text, else the longest <pre>, else the page text.
 *
 * The song goes as a form POST to /api/send in the same tab (Back returns to
 * the song page). A new tab (_blank) lost the POST body in the Claude desktop
 * app's browser, which opened /api/send as a plain GET (14 Dec 2026). Neither
 * site sets a form-action CSP that would block the POST (checked 14 Dec 2026).
 */
const SOURCE = `(function(){
var L=location,H=L.hostname,P={v:1,url:L.href,title:document.title};
try{
if(/(^|\\.)ultimate-guitar\\.com$/.test(H)){
var d=window.UGAPP.store.page.data,t=d.tab,w=d.tab_view;
if(w&&w.wiki_tab&&w.wiki_tab.content){P.site='ug';P.data={tab:{song_name:t.song_name,artist_name:t.artist_name,tonality_name:t.tonality_name},tab_view:{wiki_tab:{content:w.wiki_tab.content},meta:w.meta,versions:(w.versions||[]).map(function(x){return{tonality_name:x&&x.tonality_name}})}}}
}else if(/(^|\\.)tab4u\\.com$/.test(H)){
var c=document.getElementById('songContentTPL'),h=document.querySelector('h1');
if(c){P.site='tab4u';P.html=(h?h.outerHTML:'')+c.outerHTML}
}
}catch(e){}
if(!P.site){
var s=String(window.getSelection?getSelection():'').trim(),b='';
[].forEach.call(document.querySelectorAll('pre'),function(p){var x=p.innerText||p.textContent||'';if(x.length>b.length)b=x});
P.site='page';P.text=(s||b||document.body.innerText||document.body.textContent||'').slice(0,200000);
}
var f=document.createElement('form');f.method='POST';f.action='@ORIGIN@/api/send';f.target='_self';f.acceptCharset='UTF-8';
var i=document.createElement('input');i.type='hidden';i.name='payload';i.value=JSON.stringify(P);
f.appendChild(i);document.body.appendChild(f);f.submit();f.remove();
})()`;

/** The bookmark's address: a javascript: URL that sends the page to this Caspian. */
export function bookmarkletCode(origin: string): string {
  const code = SOURCE.replace('@ORIGIN@', origin).replace(/\n/g, '');
  return 'javascript:' + encodeURI(code).replace(/#/g, '%23');
}

/** The URL first shared with Caspian from a phone's share sheet (Android). */
export interface SharedLaunch {
  url: string;
  /** Shared text other than the link: chords the user selected on the page. */
  text: string;
}

const URL_RE = /https?:\/\/\S+/;

/**
 * What a share sheet handed Caspian (manifest share_target, GET to /?share_title=…).
 * Chrome on Android often puts a shared page's link in "text", not "url"
 * (https://developer.chrome.com/docs/capabilities/web-apis/web-share-target).
 */
export function readSharedLaunch(search: string): SharedLaunch | null {
  const q = new URLSearchParams(search);
  if (!q.has('share_text') && !q.has('share_url') && !q.has('share_title')) return null;
  const rawText = q.get('share_text') ?? '';
  const url = q.get('share_url') || rawText.match(URL_RE)?.[0] || '';
  const text = (url ? rawText.replace(url, '') : rawText).trim();
  return { url, text };
}

export function isSite(url: string, domain: string): boolean {
  try {
    const host = new URL(url).hostname.toLowerCase();
    return host === domain || host.endsWith('.' + domain);
  } catch {
    return false;
  }
}

/** Shared text that looks like a chord sheet (two or more lines), not just a page title. */
export function looksLikeSheet(text: string): boolean {
  return text.split('\n').filter(l => l.trim()).length >= 2;
}
