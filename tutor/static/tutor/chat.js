(() => {
  const byId = id => document.getElementById('pq-' + id);
  const panel = byId('chat'), log = byId('log'), launcher = byId('open');
  const form = byId('compose'), input = form.querySelector('textarea');
  const chips = byId('chips'), status = byId('status'), topic = byId('topic');
  const lesson = Number(panel.dataset.lesson) || null;
  const base = {lesson, mode: lesson ? 'lesson' : 'general', label: panel.dataset.title};
  const labels = {debug:'Debug run', general:'Programming', lesson:'Lesson', hint:'Hint only', review:'Last answer', summary:'Quiz review'};
  let scope = base, chatId = null, busy = false, inHistory = false, returnTo = launcher;

  function node(tag, text, cls) {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function button(text, action, cls) {
    const b = node('button', text, cls);
    b.type = 'button';
    b.onclick = action;
    return b;
  }
  function open(trigger) {
    returnTo = trigger;
    panel.hidden = false;
    launcher.hidden = true;
    launcher.setAttribute('aria-expanded','true');
    input.focus({preventScroll:true});
  }
  function hide() {
    panel.hidden = true;
    launcher.hidden = false;
    launcher.setAttribute('aria-expanded','false');
    returnTo.focus({preventScroll:true});
  }
  function setTopic() {
    inHistory = false;
    form.hidden = chips.hidden = byId('style').hidden = false;
    topic.textContent = [labels[scope.mode], scope.label].filter(Boolean).join(' · ');
    topic.title = topic.textContent;
    chips.replaceChildren();
    const prompts = {
      debug:['Explain this result','Where should I look first?','یک راهنمایی بده'],
      general:['Explain a concept','Show a Python example'],
      lesson:['Explain simply','Trace the code','Another example'],
      hint:['Give me a hint','What should I check first?'],
      review:['Explain my answer','Trace the code','Another example'],
      summary:['Review my mistakes','What should I practice?']
    };
    for (const text of prompts[scope.mode]) {
      chips.append(button(text, () => {
        if (busy) return;
        input.value = text === 'Explain a concept' ? 'Explain ' : text;
        input.focus();
      }));
    }
  }
  function start(next) {
    if (busy) return;
    scope = next;
    chatId = null;
    setTopic();
    status.textContent = input.value = '';
    const intro = {
      debug:'Ask about this run. Sending saves and shares its code, input and result. For updated code, run again and reopen Debug with AI.',
      hint:'I can guide your reasoning without seeing the answer key.',
      review:'Ask about your last submitted choice, even if you got it right.',
      summary:'Ask about your score, mistakes or what to practice next.',
      lesson:'Ask about this lesson, or use the hint button beside a quiz question.',
      general:'Ask about Python, debugging or another programming topic.'
    };
    log.replaceChildren(node('h2','How can I help?'), node('p',intro[scope.mode]),
                        node('small','English or فارسی · AI can make mistakes.'));
    input.focus({preventScroll:true});
  }
  function renderTurn(t, pending) {
    const me = pending || node('div',t.message,'pq-me');
    me.dir = 'auto';
    if (!pending) log.append(me);
    const answer = node('div','','pq-reply');
    answer.dir = 'auto';
    // Only the server's sanitized lesson_text output is inserted as HTML.
    answer.innerHTML = t.html;
    for (const p of answer.querySelectorAll('p,li')) p.dir = 'auto';
    for (const pre of answer.querySelectorAll('pre')) {
      const copy = button('Copy code',async () => {
        try {
          await navigator.clipboard.writeText(pre.textContent);
          copy.textContent = 'Copied';
        } catch { copy.textContent = 'Select the code to copy'; }
      });
      pre.after(copy);
    }
    log.append(node('small', t.source === 'fallback' ? 'AI unavailable · Saved study tip' :
      t.source === 'scope' ? 'Programming only' : 'AI tutor'),answer);
  }
  async function run(action) {
    if (busy) return;
    busy = true;
    const controls = [byId('history'),byId('new'),byId('close'),form.querySelector('button'),input];
    controls.forEach(c => c.disabled = true);
    status.textContent = 'Loading…';
    try { await action(); status.textContent = ''; }
    catch (err) { status.textContent = err.message || 'Try again.'; }
    finally {
      controls.forEach(c => c.disabled = false);
      busy = false;
      if (!panel.hidden && !inHistory) input.focus({preventScroll:true});
    }
  }
  async function request(suffix, payload) {
    const r = await fetch(panel.dataset.url + suffix, payload ? {
      method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':form.elements.csrfmiddlewaretoken.value},
      body:JSON.stringify(payload)
    } : {});
    if (r.redirected) throw Error('Sign in again to continue.');
    if (r.status === 404) throw Error('This conversation or lesson is unavailable.');
    const data = await r.json();
    if (!r.ok) throw Error(data.error || 'Please try again.');
    return data;
  }
  function loadThread(id, before) {
    run(async () => {
      const data = await request('?id='+id+(before ? '&before='+before : ''));
      const older = before ? [...log.children].slice(1) : [];
      scope = {mode:data.mode,label:data.question || data.lesson};
      chatId = id;
      input.value = '';
      setTopic();
      log.replaceChildren();
      if (data.more) log.append(button('Earlier messages',()=>loadThread(id,data.turns[0].id)));
      for (const turn of data.turns) renderTurn(turn);
      log.append(...older);
      log.scrollTop = before ? 0 : log.scrollHeight;
    });
  }
  function history(page=1) {
    run(async () => {
      const data = await request('?page='+page);
      inHistory = true;
      form.hidden = chips.hidden = byId('style').hidden = true;
      topic.textContent = 'Your saved conversations';
      log.replaceChildren(node('h2','History'));
      if (!data.chats.length) log.append(node('p','Send a message to start a conversation.'));
      for (const c of data.chats) {
        const row = button(c.title,()=>loadThread(c.id),'pq-row');
        row.dir = 'auto';
        row.append(node('small',(c.lesson__title || 'Programming')+' · '+new Date(c.updated).toLocaleDateString()));
        log.append(row);
      }
      if (page>1) log.append(button('Previous',()=>history(page-1)));
      if (data.more) log.append(button('Next',()=>history(page+1)));
    });
  }
  form.onsubmit = event => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message || busy) return;
    run(async () => {
      status.textContent = 'Thinking…';
      const pending = node('div',message,'pq-me');
      pending.dir = 'auto';
      if (!chatId) log.replaceChildren();
      log.append(pending);
      log.scrollTop = log.scrollHeight;
      try {
        if (!chatId && scope.mode === 'debug' && scope.debug !== scope.button.dataset.receipt)
          throw Error('Your code or run changed. Run again and reopen Debug with AI.');
        const payload = chatId ? {id:chatId,message} :
          {lesson:scope.lesson,question:scope.question,attempt:scope.attempt,debug:scope.debug,message};
        const data = await request('',{...payload,level:byId('level').value});
        chatId = data.id;
        input.value = '';
        renderTurn(data.turn,pending);
        log.scrollTop = log.scrollHeight;
      } catch (e) { pending.remove(); throw e; }
    });
  };
  input.onkeydown = e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      form.requestSubmit();
    }
  };
  launcher.onclick = () => open(launcher);
  byId('hide').onclick = hide;
  byId('close').onclick = () => { start(base); hide(); };
  byId('new').onclick = () => start(base);
  byId('history').onclick = () => history();
  document.addEventListener('keydown',e => { if (e.key === 'Escape' && !panel.hidden) hide(); });
  for (const b of document.querySelectorAll('.pq-context')) {
    b.onclick = () => {
      open(b);
      if (busy) return;
      start({lesson,debug:b.dataset.receipt,button:b,mode:b.dataset.mode,label:b.dataset.label || base.label,
             question:Number(b.dataset.question)||null,attempt:Number(b.dataset.attempt)||null});
    };
  }
  start(base);
})();
