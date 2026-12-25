(() => {
  const get = id => document.getElementById(id);
  const single = Boolean(get('builder').dataset.single);
  const lessons = [];
  let spec, outline, busy = false, saved = false;
  function notify(message, error=false) {
    const node = get('notice');
    node.textContent = message;
    node.hidden = false;
    node.classList.toggle('error',error);
  }
  function lock(id, state=true) {
    get(id).querySelectorAll('input,textarea,select,button').forEach(el => el.disabled = state);
  }
  async function request(action, fields={}) {
    const response = await fetch(location.pathname, {
      method:'POST',
      headers:{'Content-Type':'application/json',
               'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},
      body:JSON.stringify({...spec, action, ...fields})
    });
    if (response.redirected || response.status === 403) throw Error('Sign in again in another tab, then retry.');
    if (!response.headers.get('content-type')?.includes('application/json'))
      throw Error('The server did not return a draft. Check your connection.');
    const data = await response.json();
    if (!response.ok) throw Error(data.error || 'Could not complete this request.');
    return data;
  }
  function field(parent, label, value, limit, update, rows=0) {
    const wrapper = document.createElement('label');
    wrapper.textContent = label;
    const el = document.createElement(rows ? 'textarea' : 'input');
    if (rows) el.rows = rows;
    el.maxLength = limit;
    el.required = true;
    el.value = value;
    el.dir = 'auto';
    el.oninput = () => update(el.value);
    wrapper.append(el);
    parent.append(wrapper);
  }
  function showDraft(item) {
    const section = document.createElement('section');
    field(section,'Lesson ' + lessons.length + ' title',item.title,120,v => item.title = v);
    field(section,'Lesson content · Markdown',item.content,12000,v => item.content = v,12);
    item.questions.forEach((q,i) => {
      const block = document.createElement('details');
      const summary = document.createElement('summary');
      summary.textContent = 'Question ' + (i+1) + ' · ' + q.prompt;
      block.append(summary);
      field(block,'Question',q.prompt,1500,v => {
        q.prompt=v;
        summary.textContent='Question ' + (i+1) + ' · ' + v;
      },2);
      q.choices.forEach((choice,j) => field(block,'Choice '+(j+1),choice,240,v => q.choices[j]=v));
      const label = document.createElement('label');
      label.textContent = 'Correct answer';
      const select = document.createElement('select');
      for (let j=1;j<=4;j++) select.add(new Option('Choice '+j,j,false,q.key===j));
      select.onchange = () => q.key=Number(select.value);
      label.append(select);
      block.append(label);
      field(block,'Explanation',q.explanation,2000,v => q.explanation=v,3);
      section.append(block);
    });
    get('drafts').append(section);
    get('review').hidden = false;
  }
  async function writeLessons() {
    while (lessons.length < spec.lesson_count) {
      const number = lessons.length+1;
      notify('Writing lesson '+number+' of '+spec.lesson_count+' and its quiz…');
      const lesson = await request('lesson',{...outline,number});
      lessons.push(lesson);
      showDraft(lesson);
    }
    notify('Ready for review. Nothing is published or saved yet.');
    get('save').disabled = false;
    get('notice').scrollIntoView({block:'start'});
  }
  get('brief').onsubmit = async event => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    spec = {topic:get('topic').value,level:Number(get('level').value),
            language:get('language').value,lesson_count:single ? 1 : Number(get('count').value),
            question_count:Number(get('amount').value)};
    lock('brief');
    try {
      if (single) return await writeLessons();
      notify('Planning the course…');
      outline = await request('outline');
      field(get('topics'),'Course title',outline.title,120,v=>outline.title=v);
      outline.topics.forEach((name,i)=>field(get('topics'),'Lesson '+(i+1),name,120,v=>outline.topics[i]=v));
      get('notice').hidden = true;
      get('plan').hidden = false;
      get('plan').scrollIntoView({block:'start'});
    } catch (e) {
      lock('brief',false);
      notify(e.message,true);
    } finally { busy = false; }
  };
  get('plan').onsubmit = async event => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    lock('plan');
    try { await writeLessons(); }
    catch (e) {
      if (!lessons.length) lock('plan',false);
      get('write').disabled = false;
      get('write').textContent = 'Retry from lesson '+(lessons.length+1);
      notify(e.message+' Completed drafts remain in this tab.',true);
    } finally { busy = false; }
  };
  get('review').onsubmit = async event => {
    event.preventDefault();
    if (busy || lessons.length !== spec.lesson_count) return;
    busy = true;
    lock('review');
    try {
      const result = await request('save',{title:outline?.title, lessons});
      saved = true;
      location.assign(result.url);
    } catch (e) {
      lock('review',false);
      notify(e.message,true);
      get('notice').scrollIntoView();
    } finally { busy = false; }
  };
  window.addEventListener('beforeunload',event=>{
    if (!saved && (busy || outline || lessons.length)) {
      event.preventDefault();
      event.returnValue = true;
    }
  });
})();
