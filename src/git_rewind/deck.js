// Shared by the local window and the VS Code webview. Index zero is newest.
function createDeck(root, pick) {
  const hero = root.querySelector('.hero');
  hero.insertAdjacentHTML('beforeend', `
    <div class="tape" aria-hidden="true">
      <div class="reel"></div><div class="reel"></div>
      <div class="stripe"></div>
    </div>`);
  hero.insertAdjacentHTML('afterend', `
    <div class="transport" hidden>
      <button type="button" aria-label="Older" title="Older">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M1 8 8 3v10zm7 0 7-5v10z"/></svg>
      </button>
      <div class="scale"><input aria-label="Browse history, oldest to newest" type="range" min="0" step="1"></div>
      <button type="button" aria-label="Newer" title="Newer">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M15 8 8 3v10zM8 8 1 3v10z"/></svg>
      </button>
      <output aria-label="Selection number"></output>
    </div>`);
  const bar = root.querySelector('.transport');
  const [older, newer] = bar.querySelectorAll('button');
  const range = bar.querySelector('input');
  const counter = bar.querySelector('output');
  const reels = hero.querySelectorAll('.reel');
  const pad = n => String(n).padStart(2, '0');
  let position = 0, count = 0, pending;
  function paint(i) {
    if (i !== position && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const turn = i > position ? -130 : 130;
      for (const reel of reels) {
        reel.animate([{transform:'rotate('+turn+'deg)'}],{duration:360,easing:'ease-out'});
      }
    }
    position = i;
    range.value = count-1-i;
    range.setAttribute('aria-valuetext', (i+1)+' of '+count+' from newest');
    counter.textContent = pad(i+1)+' / '+pad(count);
    older.disabled = i >= count-1;
    newer.disabled = i === 0;
  }
  function jump(i) {
    clearTimeout(pending);
    if (i < 0 || i >= count) return;
    pick(i);
    if(!root.dataset?.tool) root.querySelector('#list').children[i]?.scrollIntoView({block:'nearest'});
  }
  older.onclick = () => jump(position+1);
  newer.onclick = () => jump(position-1);
  // Delay Git reads during a drag. Invalidate the previous preview immediately.
  range.oninput = () => {
    clearTimeout(pending);
    paint(count-1-Number(range.value));
    root.querySelector('#detail').inert = true;
    pending = setTimeout(()=>jump(position),100);
  };
  range.onchange = () => {
    if (root.querySelector('#detail').inert) jump(position);
  };
  return function sync(i, length) {
    clearTimeout(pending);
    root.querySelector('#detail').inert = false;
    count = length;
    bar.hidden = count < 2;
    range.max = Math.max(0,count-1);
    if (count) paint(i);
  };
}
