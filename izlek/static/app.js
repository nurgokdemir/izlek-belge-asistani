'use strict';
const $ = (id) => document.getElementById(id);
const glyphs = {
  upload: 'M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14',
  shield: 'M12 2 3.5 5v6c0 5 4 9 8.5 11 4.5-2 8.5-6 8.5-11V5ZM8 12l3 3 5-6',
  panel: 'M3 5h18v14H3zM9 5v14',
  plus: 'M12 5v14M5 12h14',
  x: 'M6 6l12 12M6 18 18 6',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9 9a3 3 0 1 1 4 2.8q-1 .5-1 2.2m0 3v.1',
  new: 'M20 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h6m7-2 4 4-10 10-5 1 1-5Z',
  layers: 'm12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5',
  up: 'M12 20V4m-7 7 7-7 7 7',
  down: 'm6 9 6 6 6-6',
  left: 'm15 6-6 6 6 6',
  right: 'm9 6 6 6-6 6',
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 4v7m4-7v7',
  doc: 'M5 2h9l5 5v15H5ZM14 2v6h5M9 12h6m-6 4h6',
  img: 'M3 4h18v16H3Zm0 13 6-6 5 5 3-3 4 4M15 8h.1',
  link: 'M6 18 18 6M7 6h11v11',
  copy: 'M8 8h13v13H8ZM15 5V3H3v12h2',
};
function icon(key) {
  const ns = 'http://www.w3.org/2000/svg',
    svg = document.createElementNS(ns, 'svg');
  for (const [k, v] of Object.entries({
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': 1.75,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': 'true',
  }))
    svg.setAttribute(k, v);
  const path = document.createElementNS(ns, 'path');
  path.setAttribute('d', glyphs[key]);
  svg.append(path);
  return svg;
}
document.querySelectorAll('[data-icon]').forEach((el) => el.prepend(icon(el.dataset.icon)));
function el(tag, txt = '', cls = '') {
  const n = document.createElement(tag);
  n.textContent = txt;
  if (cls) n.className = cls;
  return n;
}
function button(label, glyph, action, cls = '') {
  const b = el('button', label, cls);
  b.type = 'button';
  if (glyph) b.prepend(icon(glyph));
  b.onclick = action;
  return b;
}
const state = { docs: [], turns: [], history: [], reading: null, asking: false, uploading: false,
  sent: new Set(), removing: false };
let timer;
function notify(msg, error = false) {
  $('toast').textContent = msg;
  $('toast').className = error ? 'error' : '';
  $('toast').hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => ($('toast').hidden = true), error ? 6500 : 3000);
}
function disconnected() {
  $('connection').querySelector('strong').textContent = 'İzlek sunucusuna ulaşılamadı.';
  $('connection').querySelector('span').textContent = 'İzlek başlatıcısını çalıştırın ve yeniden deneyin.';
  $('connection').hidden = false;
}
$('reconnect').onclick = () => {
  refresh().catch(disconnected);
  checkModel();
};
async function api(path, method = 'GET', body, headers = {}) {
  let r;
  try {
    r = await fetch('/api/' + path, { method, body, headers: { 'X-Izlek': '1', ...headers } });
  } catch {
    disconnected();
    throw new Error('Yerel sunucuya bağlanılamadı.');
  }
  $('connection').hidden = true;
  if (r.status === 204) return;
  let result;
  try {
    result = await r.json();
  } catch {
    throw new Error('Sunucu yanıt vermedi. Uygulamayı kontrol edin.');
  }
  if (!r.ok) {
    if (path !== 'model' && r.status === 503) checkModel(result.error);
    if (path !== 'documents' && path !== 'model' && (r.status === 409 || r.status === 404))
      refresh().catch(() => {});
    throw new Error(result.error || 'İşlem tamamlanamadı.');
  }
  return result;
}
function showModel(info) {
  const status = info.ready ? 'ready' : 'offline';
  $('model').dataset.status = $('model-panel').dataset.status = status;
  $('model-name').textContent = info.ready ? info.model : 'Model hazır değil';
  $('model-status').textContent = info.ready ? 'Ollama bağlı · Modeller kurulu' : 'Ollama bağlantısını kontrol edin';
  $('model').title = info.ready ? 'Yerel Ollama · ' + info.model : 'Model hazır değil';
  $('model').setAttribute('aria-label', $('model').title + ' · Model bilgileri');
  $('model-warning').hidden = info.ready;
  $('model-values').hidden = !(info.model && info.embedding);
  $('chat-model').textContent = info.model || '';
  $('embedding-model').textContent = info.embedding || '';
  $('model-setup').hidden = info.ready;
  const instructions = $('model-setup').querySelector('p:not(#model-message)');
  instructions.hidden = $('model-commands').hidden = !!info.inferenceError;
  instructions.textContent = info.compose
    ? 'Proje klasöründe Docker Compose hizmetlerini başlatın ve eksik modelleri bu komutlarla yükleyin.'
    : 'Ollama’yı açın. Eksik modelleri terminalde bu komutlarla yükleyip bağlantıyı yeniden denetleyin.';
  $('model-message').textContent = info.message || '';
  // Only display literal local model names as shell arguments.
  const names = [info.model || 'qwen2.5:1.5b', info.embedding || 'nomic-embed-text'];
  $('model-commands').textContent = names
    .filter((name) => /^[a-z0-9][a-z0-9._:/-]*$/i.test(name))
    .map((name) => (info.compose ? 'docker compose exec ollama ' : '') + 'ollama pull ' + name)
    .join('\n');
}
let checkingModel = false;
async function checkModel(errorMessage) {
  if (checkingModel) return;
  checkingModel = true;
  $('model-refresh').disabled = true;
  $('model-status').textContent = 'Ollama kontrol ediliyor…';
  try {
    const info = await api('model');
    if (info.ready && typeof errorMessage === 'string') {
      Object.assign(info, { ready: false, inferenceError: true, message: errorMessage });
    }
    showModel(info);
  } catch (error) {
    showModel({ ready: false, message: error.message });
  } finally {
    checkingModel = false;
    $('model-refresh').disabled = false;
  }
}
$('model-refresh').onclick = checkModel;
function isLocked() {
  return state.asking || state.uploading || state.removing;
}
const answerMode = $('answer-mode');
const initialMode = new URLSearchParams(location.search).get('mode');
if (['general', 'web'].includes(initialMode)) answerMode.value = initialMode;
const modeHints = {
  document: 'Yalnızca belgeden doğrulanabilen bilgiler kullanılır.',
  general: 'Qwen, varsa belgenizi ve kendi bilgisini kullanır. İnternette arama yapılmaz.',
  web: 'Qwen web kaynaklarını kullanır. Göndermeden önce arama ifadesini ve kaynağı seçersiniz.',
};
function changeMode() {
  resetContext();
  mode();
}
answerMode.onchange = changeMode;
function controls() {
  const locked = isLocked(),
    n = state.docs.length,
    strict = answerMode.value === 'document';
  answerMode.disabled = locked;
  $('mode-control').dataset.mode = answerMode.value;
  $('hint').textContent = modeHints[answerMode.value];
  for (const key of ['begin', 'sample', 'upload', 'attach', 'reset', 'clear']) $(key).disabled = locked;
  $('question').disabled = state.asking;
  $('question').placeholder = !strict ? 'Sorunuzu yazın…' : n || state.uploading ? 'Belgeleriniz hakkında bir soru sorun…' : 'Bir dosya ekleyin ve sorunuzu yazın…';
  $('scope').disabled = !n || locked;
  $('scope').parentElement.hidden = n < 2;
  $('send').disabled = $('ask-retry').disabled = (!n && strict) || locked || $('question').value.trim().length < 2;
  document.querySelectorAll('.remove,#suggestions button,#attachments .ready .detach,.general-retry')
    .forEach((b) => (b.disabled = locked));
  document.querySelector('.length').textContent =
    $('question').value.length >= 425 ? $('question').value.length + '/500' : '';
}
function drawer(open) {
  document.body.classList.toggle('drawer', open);
  $('shade').hidden = !open;
}
$('menu').onclick = () => drawer(true);
$('close-side').onclick = $('shade').onclick = () => drawer(false);
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') drawer(false);
});
function suggestions() {
  const docs = state.docs.filter((d) => !$('scope').value || d.id === $('scope').value);
  const qs = [];
  if (docs.length === 1 && docs[0].digit)
    qs.push('Görselde hangi rakam yazıyor?');
  else if (docs.some((d) => d.example))
    qs.push(
      'Kıyı Atölyesi ne zaman düzenlenecek?',
      'Öğrenci bileti ne kadar?',
      'Atölye koordinatörü kim?'
    );
  else if (docs.length) {
    if (docs.length === 1) qs.push('Bu belge neyle alakalı?');
    if (docs.length === 1 && docs[0].ocr_pages) qs.push('Görselde ne yazıyor?');
    qs.push(docs.length === 1 ? 'Belgeyi özetle' : 'Belgeleri özetle');
  }
  $('suggestions').replaceChildren();
  for (const q of qs) $('suggestions').append(button(q, null, () => submit(q)));
  $('suggestions').hidden = !qs.length;
}
function mode() {
  const chatting = state.turns.length > 0 || state.asking;
  $('welcome').hidden = chatting;
  $('chat').hidden = !chatting;
  $('export').hidden = $('reset').hidden = !state.turns.length;
  $('start').hidden = !!state.docs.length;
  if (state.docs.length) {
    $('headline').textContent = state.docs.length === 1 ? 'Belgeniz hazır.' : 'Belgeleriniz hazır.';
    $('intro').textContent = state.docs.some(
      (d) => d.example && (!$('scope').value || d.id === $('scope').value)
    )
      ? 'Bir öneri seçin veya kendi sorunuzu yazın.'
      : 'Önizlemeyi açmak için dosyaya dokunun veya aşağıya sorunuzu yazın.';
    if (state.docs.length === 1 && state.docs[0].digit) {
      $('headline').textContent = 'Okunan rakam ' + state.docs[0].digit_value;
      $('intro').textContent = 'El yazısı modeli tek bir rakam okudu. Belge adına tıklayarak fotoğrafla karşılaştırabilirsiniz.';
    }
  } else if (answerMode.value !== 'document') {
    $('headline').textContent = answerMode.value === 'web' ? 'Web’den destek alın.' : 'Qwen’e sorun.';
    $('intro').textContent = 'Bir konu hakkında soru sorun veya açıklama için bir belge ekleyin.';
  } else {
    $('headline').textContent = 'Belgelerinize sorun.';
    $('intro').replaceChildren(
      'Belgenizi seçin, buraya sürükleyin veya görseli yapıştırın. ',
      el('br'),
      'Sorunuzu sorun ve yanıtı kaynağında görün.'
    );
  }
  suggestions();
  controls();
}
// Keep the on-screen transcript for export, but never carry a prompt or answer
// over to a different document selection.
function resetContext() {
  state.history = [];
  $('ask-error').hidden = true;
}
function clearChat() {
  resetContext();
  state.turns = [];
  state.sent.clear();
  $('chat').replaceChildren();
  $('question').value = '';
  drawAttachments();
  mode();
}
function attachment(name, src, open, remove) {
  const tile = el('div', '', 'attachment ' + (open ? 'ready' : 'pending'));
  const pdf = name.toLowerCase().endsWith('.pdf');
  const preview = button('', pdf ? 'doc' : 'img', open, 'thumbnail');
  preview.title = name;
  preview.setAttribute('aria-label', name + (open ? ' önizlemesini aç' : ' yükleniyor'));
  preview.disabled = !open;
  if (src) {
    const image = el('img');
    image.alt = '';
    image.onerror = () => image.remove();
    image.src = src;
    preview.append(image);
  }
  if (pdf) preview.append(el('span', 'PDF', 'pdf-label'));
  const close = button('', 'x', remove, 'detach');
  close.title = 'Eki kaldır';
  close.setAttribute('aria-label', name + ' ekini kaldır');
  tile.append(preview, close);
  return tile;
}
function drawAttachments() {
  const strip = $('attachments');
  const previous = new Map([...strip.querySelectorAll('.ready')].map((tile) => [tile.dataset.id, tile]));
  const drafts = state.docs.filter((doc) =>
    !state.sent.has(doc.id) && (!$('scope').value || doc.id === $('scope').value));
  const tiles = drafts.map((doc) => {
    if (previous.has(doc.id)) return previous.get(doc.id);
    const tile = attachment(doc.name, '/api/documents/' + doc.id + '/pages/1?image=1',
      () => read(doc.id, 1), () => removeAttachment(doc.id));
    tile.dataset.id = doc.id;
    return tile;
  });
  strip.replaceChildren(...tiles, ...strip.querySelectorAll('.pending'));
  strip.hidden = !strip.childElementCount;
}
async function removeAttachment(id) {
  if (isLocked() || state.sent.has(id)) return;
  state.removing = true;
  controls();
  try {
    await api('documents/' + id, 'DELETE');
    // A draft has no references in prior answers. Preserve the chat and typed question.
    ++refreshVersion;
    state.docs = state.docs.filter((doc) => doc.id !== id);
    resetContext();
    drawDocuments();
  } catch (e) {
    notify(e.message, true);
  } finally {
    state.removing = false;
    controls();
  }
}
function drawDocuments() {
  const scope = $('scope'),
    value = scope.value;
  scope.replaceChildren(new Option('Tüm belgeler', ''));
  $('files').replaceChildren();
  $('count').textContent = state.docs.length;
  $('empty-side').hidden = !!state.docs.length;
  $('clear').hidden = !state.docs.length;
  for (const doc of state.docs) {
    scope.add(new Option(doc.name, doc.id));
    const row = el('div', '', 'file');
    row.dataset.id = doc.id;
    const open = button(
      '',
      doc.name.toLowerCase().endsWith('.pdf') ? 'doc' : 'img',
      () => read(doc.id, 1),
      'file-open'
    );
    const text = el('div');
    text.append(
      el('strong', doc.name),
      el(
        'small',
        doc.pages +
          ' sayfa · ' +
          (doc.digit ? 'El yazısı · ' + doc.digit_value : doc.ocr_pages ? 'OCR' + (doc.warnings.length ? ' · Uyarı' : '') : 'Metin')
      )
    );
    open.title = doc.name;
    open.append(text);
    const remove = button(
      '',
      'x',
      () =>
        confirmAction('Belge silinsin mi?', doc.name + ' ve mevcut sohbet silinecek.', () =>
          del(doc.id)
        ),
      'remove'
    );
    remove.setAttribute('aria-label', doc.name + ' belgesini sil');
    row.append(open, remove);
    $('files').append(row);
  }
  if (state.docs.some((d) => d.id === value)) scope.value = value;
  choose();
  mode();
}
function choose() {
  drawAttachments();
  document
    .querySelectorAll('.file')
    .forEach((row) => row.classList.toggle('chosen', row.dataset.id === $('scope').value));
  suggestions();
}
$('scope').onchange = () => {
  resetContext();
  choose();
  mode();
};
let refreshVersion = 0;
async function refresh() {
  const version = ++refreshVersion;
  const info = await api('documents');
  if (version !== refreshVersion) return;
  if (state.docs.some((old) => !info.documents.some((d) => d.id === old.id))) clearChat();
  else if (state.docs.length !== info.documents.length) resetContext();
  state.docs = info.documents;
  state.googleConfigured = info.google_configured === true;
  $('ocr-state').textContent = info.ocr
    ? 'Türkçe ve İngilizce OCR hazır.'
    : 'OCR bulunamadı. Yalnızca metin katmanlı PDF yükleyebilirsiniz.';
  drawDocuments();
}
async function upload(files) {
  if (!files.length || isLocked()) return;
  state.uploading = true;
  ++refreshVersion;
  drawer(false);
  controls();
  const messages = [];
  let failed = false;
  const strip = $('attachments');
  const hasDraft = !!strip.querySelector('.ready');
  const queue = files.map((f) => {
    const name = f ? f.name : 'Kiyi-Atolyesi.pdf';
    const url = f && f.size <= 15 * 1024 * 1024 && /\.(png|jpe?g)$/i.test(name)
      ? URL.createObjectURL(f) : null;
    const item = { f, name, url, cancelled: false, processed: false };
    item.tile = attachment(name, url, null, () => {
      item.cancelled = true;
      item.tile.remove();
      strip.hidden = !strip.childElementCount;
    });
    strip.append(item.tile);
    return item;
  });
  strip.hidden = false;
  strip.scrollLeft = strip.scrollWidth;
  const added = [];
  for (const [position, item] of queue.entries()) {
    if (item.cancelled) continue;
    const { f, name } = item;
    $('busy').hidden = false;
    $('busy').textContent = (files.length > 1 ? (position + 1) + '/' + files.length + ' · ' : '') + name + ' okunuyor…';
    try {
      if (f && f.size > 15 * 1024 * 1024) throw new Error('Dosya en fazla 15 MB olabilir.');
      const r = f
        ? await api('documents', 'POST', f, {
            'X-Filename': encodeURIComponent(name),
            'Content-Type': 'application/octet-stream',
          })
        : await api('example', 'POST');
      item.processed = true;
      item.tile.querySelector('.detach').disabled = true;
      if (item.cancelled) {
        // Do not delete an older document when a duplicate upload is cancelled.
        if (r.added) await api('documents/' + r.document.id, 'DELETE');
        continue;
      }
      if (!r.added) messages.push(name + ' zaten yüklü.');
      else {
        added.push(r.document.id);
        if (r.document.warnings.length) messages.push(name + ' için bazı sayfalar eksik okundu.');
      }
    } catch (e) {
      item.tile.remove();
      if (item.cancelled && !item.processed) continue;
      messages.push(name + ' — ' + e.message);
      failed = true;
    }
  }
  $('busy').hidden = true;
  try {
    await refresh();
    if (added.length) {
      $('scope').value = added.length === 1 && state.sent.size && !hasDraft ? added[0] : '';
      resetContext();
      choose();
    }
  } catch (e) {
    messages.push(e.message);
    failed = true;
  } finally {
    for (const item of queue) {
      item.tile.remove();
      if (item.url) URL.revokeObjectURL(item.url);
    }
    strip.hidden = !strip.childElementCount;
    state.uploading = false;
    controls();
  }
  if (messages.length) notify(messages.join(' '), failed);
  if (state.docs.length && !failed) {
    drawer(false);
    if (window.innerWidth > 850) $('question').focus();
  }
}
$('file').onchange = () => {
  upload([...$('file').files]);
  $('file').value = '';
};
$('upload').onclick = $('begin').onclick = $('attach').onclick = () => $('file').click();
$('sample').onclick = () => upload([null]);
document.addEventListener('paste', (event) => {
  if (isLocked() || document.querySelector('dialog[open]')) return;
  const files = [...(event.clipboardData?.files || [])];
  if (!files.length) return;
  event.preventDefault();
  upload(files);
});
let dragDepth = 0;
document.addEventListener('dragenter', (e) => {
  if (e.dataTransfer.types.includes('Files') && !document.querySelector('dialog[open]')) {
    dragDepth++;
    $('drop').hidden = false;
  }
});
document.addEventListener('dragover', (e) => e.preventDefault());
document.addEventListener('dragleave', () => {
  if (--dragDepth <= 0) {
    dragDepth = 0;
    $('drop').hidden = true;
  }
});
document.addEventListener('drop', (e) => {
  e.preventDefault();
  dragDepth = 0;
  $('drop').hidden = true;
  if (!document.querySelector('dialog[open]')) upload([...e.dataTransfer.files]);
});
function confirmAction(title, msg, action, label = 'Sil') {
  $('confirm-title').textContent = title;
  $('confirm-detail').textContent = msg;
  $('accept').textContent = label;
  $('accept').onclick = () => {
    $('confirm').close();
    action();
  };
  $('confirm').showModal();
}
async function del(id) {
  try {
    await api('documents' + (id ? '/' + id : ''), 'DELETE');
    clearChat();
    await refresh();
    notify(id ? 'Belge silindi.' : 'Tüm belgeler silindi.');
  } catch (e) {
    notify(e.message, true);
  }
}
$('clear').onclick = () =>
  confirmAction('Tüm belgeler silinsin mi?', 'Bu oturumdaki belgeler ve sohbet silinecek.', () => del());
$('reset').onclick = () =>
  confirmAction(
    'Yeni sohbet açılsın mı?',
    'Sohbet temizlenecek. Yüklediğiniz belgeler kalacak.',
    clearChat,
    'Yeni sohbet'
  );
$('help').onclick = $('model').onclick = $('model-details').onclick = () => {
  $('info').showModal();
  $('info').scrollTop = 0;
  checkModel();
};
document
  .querySelectorAll('[data-close]')
  .forEach((b) => (b.onclick = () => b.closest('dialog').close()));
document.querySelectorAll('dialog').forEach((d) =>
  d.addEventListener('click', (e) => {
    const r = d.getBoundingClientRect();
    if (
      e.target === d &&
      (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
    )
      d.close();
  })
);
function read(id, page, quote = '') {
  const doc = state.docs.find((d) => d.id === id);
  if (!doc) return;
  drawer(false);
  state.reading = { doc, page, quote, sourcePage: page, view: quote && !doc.digit ? 'text' : 'original' };
  $('filename').textContent = doc.name;
  $('reader').showModal();
  paintPage();
}
let paintId = 0;
async function paintPage() {
  const version = ++paintId;
  const { doc, page, quote, sourcePage, view } = state.reading;
  const path = 'documents/' + doc.id + '/pages/' + page;
  $('page-no').textContent = page + ' / ' + doc.pages;
  $('prev').disabled = page === 1;
  $('next').disabled = page === doc.pages;
  for (const key of ['original', 'text']) $(key).classList.toggle('active', view === key);
  $('preview').textContent = 'Sayfa açılıyor…';
  $('reader-foot').textContent = '';
  try {
    const p = await api(path);
    if (version !== paintId) return;
    $('kind').textContent = p.kind === 'digit' ? 'El yazısı · Okunan rakam ' + p.text :
      p.method === 'ocr' ? 'Optik karakter tanıma · OCR' : 'Metin katmanı';
    const focus = sourcePage === page ? quote : '';
    $('reader-foot').textContent =
      p.warning ||
      (focus
        ? '“' + focus + '”'
        : p.method === 'ocr'
        ? 'Rakamları ve özel adları özgün sayfadan kontrol edin.'
        : 'Özgün sayfa ile okunan metin arasında geçiş yapabilirsiniz.');
    if (view === 'original') {
      const img = el('img');
      img.alt = doc.name + ' — ' + page + '. sayfa';
      img.src = '/api/' + path + '?image=1';
      img.onerror = () => {
        if (version === paintId)
          $('preview').textContent = 'Önizleme açılamadı. Okunan metni inceleyin.';
      };
      $('preview').replaceChildren(img);
    } else {
      const pre = el('pre'),
        index = focus ? p.text.indexOf(focus) : -1;
      if (index < 0) pre.textContent = p.text || 'Bu sayfada okunabilir metin yok.';
      else pre.append(p.text.slice(0, index), el('mark', focus), p.text.slice(index + focus.length));
      $('preview').replaceChildren(pre);
    }
    $('preview').scrollTop = 0;
    $('preview').querySelector('mark')?.scrollIntoView({ block: 'center' });
  } catch (e) {
    $('preview').textContent = e.message;
  }
}
for (const key of ['original', 'text'])
  $(key).onclick = () => {
    state.reading.view = key;
    paintPage();
  };
$('prev').onclick = () => {
  state.reading.page--;
  paintPage();
};
$('next').onclick = () => {
  state.reading.page++;
  paintPage();
};
function renderTurn(question) {
  const article = el('article', '', 'turn');
  const previews = $('attachments').querySelectorAll('.ready');
  if (previews.length) {
    const media = el('div', '', 'sent-attachments');
    for (const tile of previews) {
      tile.querySelector('.detach').remove();
      media.append(tile);
    }
    $('attachments').hidden = true;
    article.append(media);
  }
  article.append(el('p', question, 'query'));
  const who = el('div', 'İzlek', 'speaker'),
    logo = el('img');
  logo.alt = '';
  logo.src = '/static/mark.svg';
  who.prepend(logo);
  const progress = answerMode.value === 'web' ? 'Web kaynakları inceleniyor ve yanıt hazırlanıyor…'
    : answerMode.value === 'general' ? 'Qwen açıklamayı hazırlıyor…' : 'Kaynaklar inceleniyor ve yanıt hazırlanıyor…';
  article.append(who, el('p', progress, 'thinking'));
  $('chat').append(article);
  return article;
}
function webSources(t) {
  return t.references || (t.reference ? [t.reference] : []);
}
function format(t) {
  return [
    '## ' + t.question,
    '',
    ...(t.engine === 'ollama' && t.model ? ['Ollama · ' + t.model, ''] : []),
    ...(t.mode === 'general' ? ['Qwen · Genel bilgi · Belgeyle doğrulanmadı', ''] : []),
    ...webSources(t).map((r) => 'Web + Qwen · ' + (r.engine || 'Vikipedi') + ' · ' + r.title + ' · ' + r.url),
    t.answer,
    '',
    ...(t.original ? ['Qwen · İngilizce açıklama', t.original, ''] : []),
    ...t.sources.map((s) => '- ' + s.name + ' · s. ' + s.page + ' — “' + s.quote + '”'),
  ].join('\n');
}
function showAnswer(article, turn) {
  article.querySelector('.thinking').remove();
  const open = turn.mode === 'general' || turn.mode === 'web';
  const details = [];
  if (turn.extractive) details.push('Belgeden seçilen satırlar');
  if (turn.calculated) details.push('Birim fiyattan hesaplandı');
  if (turn.engine === 'ollama' && turn.model) details.push('Ollama', turn.model);
  if (Number.isFinite(turn.elapsed_ms)) {
    const seconds = (turn.elapsed_ms / 1000).toLocaleString('tr-TR', { maximumFractionDigits: 1 });
    details.push(turn.elapsed_ms < 100 ? '< 0,1 sn' : seconds + ' sn');
  }
  if (details.length) article.querySelector('.speaker').append(el('small', details.join(' · '), 'answer-meta'));
  if (turn.sources.length === 1 && turn.sources[0].kind === 'digit')
    article.append(el('small', 'Görselde okunan rakam'));
  if (open) {
    article.append(el('p', turn.search_only ? 'Web · Yalnızca arama sonuçları' : turn.reference ? 'Web + Qwen · Model açıklaması' :
      'Genel bilgi · Belgeyle doğrulanmadı', 'origin'));
  }
  article.append(el('p', turn.answer, 'response' + (turn.supported || open ? '' : ' unsupported')));
  if (turn.original) {
    const original = el('details', '', 'original');
    const english = el('p', turn.original);
    english.lang = 'en';
    original.append(el('summary', 'Qwen’in İngilizce açıklaması'), english);
    article.append(original);
  }
  const refs = webSources(turn);
  if (refs.length) {
    const group = el('div', '', 'web-references');
    const kinds = {page:'Sayfa metni', snippet:'Arama özeti', headline:'Haber başlığı'};
    refs.forEach((ref, i) => {
      if (!/^https:\/\//i.test(ref.url)) return;
      const link = el('a', '', 'reference-link');
      link.href = ref.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      const site = ref.publisher || link.hostname.replace(/^www\./, '');
      const meta = [kinds[ref.kind] || 'Sayfa metni', ref.date].filter(Boolean).join(' · ');
      link.title = ref.title;
      link.append(el('small', (i + 1) + ' · ' + site), el('strong', ref.section || ref.title), el('small', meta));
      group.append(link);
    });
    article.append(el('h3', 'Web kaynakları · ' + (refs[0].engine || 'Vikipedi'), 'source-heading'), group);
  }
  if (!turn.supported && !open) {
    const retry = button('Genel bilgiye geç', 'book', () => {
      if (isLocked()) return;
      answerMode.value = 'general';
      changeMode();
      if (!$('question').value.trim()) $('question').value = turn.question;
      controls();
      $('question').focus();
    }, 'general-retry');
    article.append(retry);
    const selected = state.docs.filter((d) => !$('scope').value || d.id === $('scope').value);
    if (selected.length === 1) {
      const doc = selected[0];
      if (doc.digit) {
        article.append(el('p', 'Fotoğrafta yalnızca ' + doc.digit_value + ' rakamı okundu.', 'reading-note'));
      }
      const inspect = button(doc.digit ? 'Fotoğrafı incele' : 'Okunan metni incele', 'book', () => {
        read(doc.id, 1);
        if (!doc.digit) $('text').click();
      }, 'copy');
      article.append(inspect);
    } else if (selected.length > 1) {
      article.append(el('p', 'Aramayı daraltmak için aşağıdaki listeden tek bir belge seçebilirsiniz.', 'reading-note'));
    }
  }
  if (turn.sources.length) {
    const refs = el('div', '', 'evidence');
    const heading = turn.sources.length === 1 ? 'Kaynak' : 'Kaynaklar';
    refs.setAttribute('role', 'group');
    refs.setAttribute('aria-label', heading);
    for (const s of turn.sources) {
      const b = button('', 'doc', () => read(s.document_id, s.page, s.quote));
      b.append(
        el('span', s.name),
        el('small', 's. ' + s.page + (s.kind === 'digit' ? ' · El yazısı' : s.method === 'ocr' ? ' · OCR' : '')),
        icon('link')
      );
      b.title = s.quote;
      refs.append(b);
    }
    article.append(el('h3', heading, 'source-heading'), refs);
  }
  const copy = button(
    'Kopyala',
    'copy',
    async () => {
      try {
        await navigator.clipboard.writeText(turn.answer);
        notify('Yanıt kopyalandı.');
      } catch {
        notify('Tarayıcı panoya erişemedi.', true);
      }
    },
    'copy'
  );
  article.append(copy);
}
function scrollEnd(article) {
  requestAnimationFrame(() => {
    const flow = $('flow');
    flow.scrollTop = flow.scrollHeight;
    const heading = article?.isConnected && article.querySelector('.speaker');
    if (heading) {
      // Tall replies should start at the answer, not below it at the last link.
      const top = heading.getBoundingClientRect().top - flow.getBoundingClientRect().top;
      if (top < 10) flow.scrollTop += top - 10;
    }
  });
}
let webQuestion = '';
const provider = $('web-provider');
const searchKey = $('search-key');
const providerInfo = {
  wide: 'DuckDuckGo’da aranır. İlgili sonuç bulunmazsa Google Haberler ve Vikipedi denenir. En fazla üç siteden metin okunur.',
  google: 'Google sonuçları SerpApi üzerinden alınır. En fazla üç site okunur. Bu arama SerpApi kotanızdan düşebilir.',
  news: 'Google Haberler’de farklı yayınların başlıkları ve tarihleri aranır. Haberlerin tam metni okunmaz.',
  wikipedia: 'Yalnızca Türkçe ve İngilizce Vikipedi’de aranır. Yazım düzeltmesi yapılabilir.',
};
function showProvider() {
  $('web-info').textContent = providerInfo[provider.value];
  const needsKey = provider.value === 'google' && !state.googleConfigured;
  $('search-key-wrap').hidden = searchKey.disabled = !needsKey;
  searchKey.required = needsKey;
  searchKey.value = '';
}
function googleLink() {
  const query = $('web-topic').value.trim();
  const link = $('google-open');
  link.hidden = query.length < 2;
  if (link.hidden) link.removeAttribute('href');
  else link.href = 'https://www.google.com/search?q=' + encodeURIComponent(query);
}
provider.onchange = showProvider;
$('web-topic').oninput = googleLink;
$('web-dialog').onclose = () => { searchKey.value = ''; };
$('web-form').onsubmit = (event) => {
  event.preventDefault();
  const topic = $('web-topic').value.trim();
  if (topic.length < 2) return;
  const key = searchKey.disabled ? '' : searchKey.value.trim();
  searchKey.value = '';
  $('web-dialog').close();
  submit(webQuestion, topic, key);
};
async function submit(q, topic = '', key = '') {
  const question = q.trim();
  const currentMode = answerMode.value;
  if (isLocked() || (!state.docs.length && currentMode === 'document') || question.length < 2) return;
  if (currentMode === 'web' && !topic) {
    webQuestion = question;
    $('web-topic').value = question.length <= 160 ? question.replace(/\s+nedir[?!.]*$/i, '') : '';
    showProvider();
    googleLink();
    $('web-dialog').showModal();
    $('web-topic').focus();
    return;
  }
  state.asking = true;
  $('ask-error').hidden = true;
  mode();
  const article = renderTurn(question);
  const progress = setTimeout(() => {
    const thinking = article.querySelector('.thinking');
    if (thinking) thinking.textContent = 'Yanıt bekleniyor. İlk soruda modelin yüklenmesi biraz sürebilir.';
  }, 8000);
  $('question').value = '';
  scrollEnd();
  try {
    const result = await api(
      'ask',
      'POST',
      JSON.stringify({ question, mode: currentMode, document_id: $('scope').value || null,
          history: state.history, ...(currentMode === 'web' ? {web_topic: topic, web_confirmed: true,
            web_provider: provider.value} : {}) }),
        { 'Content-Type': 'application/json', ...(key ? {'X-Izlek-Search-Key': key} : {}) }
    );
    const turn = { ...result, question };
    showAnswer(article, turn);
    article.querySelectorAll('.attachment').forEach((tile) => state.sent.add(tile.dataset.id));
    state.turns.push(turn);
    if ((turn.supported && turn.sources.length) || turn.mode === 'general' || (turn.mode === 'web' && !turn.search_only)) {
      state.history.push({ question, answer: turn.answer.slice(0, 700) });
      state.history = state.history.slice(-2);
    }
    if ($('model').dataset.status !== 'ready' || $('model-name').textContent !== turn.model) checkModel();
  } catch (e) {
    article.remove();
    drawAttachments();
    $('question').value = question;
    $('ask-error-message').textContent = e.message;
    $('ask-error').hidden = false;
  } finally {
    clearTimeout(progress);
    state.asking = false;
    mode();
    scrollEnd(article);
    if (innerWidth > 850) $('question').focus();
  }
}
$('ask-retry').onclick = () => submit($('question').value);
$('question').addEventListener('input', () => {
  $('ask-error').hidden = true;
  controls();
});
$('question').onkeydown = (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    submit(e.target.value);
  }
};
$('ask').onsubmit = (e) => {
  e.preventDefault();
  submit($('question').value);
};
$('export').onclick = () => {
  const text = '# İzlek · Soru ve yanıtlar\n\n' + state.turns.map(format).join('\n\n');
  const a = el('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }));
  a.download = 'izlek-sohbet.txt';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
refresh().catch(disconnected);
checkModel();
