(() => {
  const get = id => document.getElementById(id);
  const single = Boolean(get('builder').dataset.single);
  const lessons = [];
  let spec, outline, busy = false, saved = false;
  const formats = {TRUE_FALSE:'True or false', SHORT_TEXT:'Short text', MCQ:'Multiple choice', FILL_BLANK:'Fill in the blanks',
    CODE_COMPLETION:'Complete code', CODING:'Python challenge'};
  function setFormats() {
    const parent = get('formats');
    const count = Math.max(1,Math.min(6,Math.floor(Number(get('amount').value))));
    while (parent.children.length > count) parent.lastChild.remove();
    while (parent.children.length < count) {
      const label = document.createElement('label');
      label.textContent = 'Question ' + (parent.children.length+1);
      const select = document.createElement('select');
      for (const [key,title] of Object.entries(formats)) select.add(new Option(title,key,false,key==='MCQ'));
      label.append(select);
      parent.append(label);
    }
  }
  setFormats();
  get('amount').oninput = setFormats;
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
  function field(parent, label, value, limit, update, rows=0, required=true) {
    const wrapper = document.createElement('label');
    wrapper.textContent = label;
    const el = document.createElement(rows ? 'textarea' : 'input');
    if (rows) el.rows = rows;
    el.maxLength = limit;
    el.required = required;
    el.value = value;
    el.dir = 'auto';
    el.oninput = () => update(el.value);
    wrapper.append(el);
    parent.append(wrapper);
    return el;
  }
  function flagOmission(block, control, name) {
    const issue = document.createElement('p');
    issue.className = 'error';
    issue.textContent = name + ' is required. Complete it before saving.';
    control.parentElement.append(issue);
    function check() {
      const missing = !control.value.trim();
      issue.hidden = !missing;
      control.setCustomValidity(missing ? issue.textContent : '');
      if (missing) block.open = true;
    }
    control.addEventListener('input', check);
    control.addEventListener('invalid', () => { block.open = true; });
    check();
  }
  function action(parent, title, run) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = title;
    button.onclick = run;
    parent.append(button);
    return button;
  }
  function showIssues(section, item) {
    section.querySelectorAll('details').forEach((block,i) => {
      const warning = block.querySelector('.problem');
      warning.textContent = item.issues[i] || '';
      warning.hidden = !warning.textContent;
      if (!warning.hidden) block.open = true;
    });
  }
  async function checkLesson(section, item) {
    const result = await request('check', {lesson:item});
    item.issues = result.issues;
    showIssues(section,item);
    return Object.keys(item.issues).length;
  }
  function showDraft(item, previous=null, expanded=-1) {
    const section = document.createElement('section');
    const number = lessons.indexOf(item)+1;
    item.removed ||= [];
    item.issues ||= {};
    const status = document.createElement('p');
    status.setAttribute('role','status');
    status.textContent = [item.notice, item.repaired?.length ?
      'AI repaired question(s) '+item.repaired.join(', ')+'. Verify the answers before saving.' : '',
      item.repair_failed ? 'Automatic repair could not resolve everything. Edit or regenerate the flagged questions.' : ''].filter(Boolean).join(' ');
    section.append(status);
    field(section,'Lesson ' + number + ' title',item.title,120,v => item.title = v);
    field(section,'Lesson content · Markdown',item.content,12000,v => item.content = v,12);
    async function run(message, task) {
      if (busy) return;
      busy = true;
      status.textContent = message;
      status.className = '';
      const enabled = [...get('review').querySelectorAll('input:enabled,textarea:enabled,select:enabled,button:enabled')];
      enabled.forEach(el => el.disabled=true);
      try { await task(); }
      catch(e) { status.className='error'; status.textContent=e.message; status.scrollIntoView({block:'center'}); }
      finally { enabled.forEach(el => el.disabled=false); busy=false; }
    }
    action(section,'Check questions', () => run('Checking without AI…',async () => {
      const count = await checkLesson(section,item);
      status.textContent = count ? 'Questions needing edits: '+count : 'Question fields are valid. Review the answers before saving.';
    }));
    item.questions.forEach((q,i) => {
      const block = document.createElement('details');
      const summary = document.createElement('summary');
      const prefix = (i+1)+' · '+formats[q.kind || 'MCQ']+' · ';
      summary.textContent = prefix + q.prompt;
      block.open = expanded === i;
      const warning = document.createElement('p');
      warning.className = 'problem error';
      warning.setAttribute('role','alert');
      block.append(summary,warning);
      block.addEventListener('input', () => {
        if (!warning.hidden) {
          warning.hidden=true;
          delete item.issues[i];
          status.textContent='Edited. Use Check questions to validate without calling AI.';
        }
      });
      const actions = document.createElement('div');
      actions.className = 'row';
      block.append(actions);
      action(actions,'Regenerate question', () => {
        if (busy || !confirm('Use one AI request to replace only question '+(i+1)+'? This will replace its edits if successful.')) return;
        run('Generating a new question…', async () => {
          const result = await request('regenerate',{lesson:item, number:i+1});
          item.questions[i] = result.question;
          delete item.issues[i];
          item.notice = 'Question '+(i+1)+' replaced. Review the new answer before saving.';
          item.repaired = [];
          item.repair_failed = false;
          showDraft(item,section,i);
        });
      });
      if (item.questions.length > 1) action(actions,'Delete question', () => {
        if (busy || !confirm('Remove question '+(i+1)+' from this unsaved lesson?')) return;
        const positions = spec.kinds.map((_,j)=>j).filter(j=>!item.removed.includes(j));
        item.removed.push(positions[i]);
        item.questions.splice(i,1);
        const updated = {};
        for (let j=0;j<item.questions.length;j++) {
          const prior = item.issues[j < i ? j : j+1];
          if (prior) updated[j]=prior;
        }
        item.issues=updated;
        item.repaired=[];
        item.notice='Question deleted. The remaining questions have been renumbered.';
        item.repair_failed=false;
        showDraft(item,section);
      });
      const prompt = field(block,'Question',q.prompt,1500,v => {
        q.prompt=v;
        summary.textContent=prefix+v;
      },2);
      flagOmission(block, prompt, 'Question');
      const edit = (key,title,limit,rows,required=true) => {
        const control = field(block,title,q[key],limit,v=>q[key]=v,rows,required);
        if (required && !key.startsWith('stdout_')) flagOmission(block, control, title);
        return control;
      };
      if (q.kind === 'TRUE_FALSE') {
        const label = document.createElement('label');
        label.textContent = 'Correct answer';
        const select = document.createElement('select');
        select.required = true;
        select.add(new Option('Choose an answer','',false,!q.answers));
        for (const answer of ['True','False']) select.add(new Option(answer,answer,false,q.answers===answer));
        select.onchange = () => q.answers=select.value;
        label.append(select);
        block.append(label);
        flagOmission(block, select, 'Correct answer');
      } else if (q.kind === 'SHORT_TEXT') {
        edit('answers','Accepted answers · one per line, case sensitive',2410,3);
      } else if (q.kind === 'FILL_BLANK') {
        edit('bank','Options · one per line',6000,5);
        edit('sentence','Text or code · [[1]] refers to option 1',12000,5);
      } else if (q.kind === 'CODE_COMPLETION') {
        edit('template','Code · use [[?]] for each blank',12000,5);
        edit('keys','Answers · one line per blank, separate alternatives with | surrounded by spaces',6000,4);
      } else if (q.kind === 'CODING') {
        edit('starter_code','Starter code',8000,5,false);
        const tip = document.createElement('p');
        tip.textContent = 'For fixed output, fill only the public expected output and leave all inputs and private tests empty. If the program reads input, add a private test with a different input.';
        block.append(tip);
        for (let n=0;n<4;n++) {
          const title = n ? 'Private test '+n : 'Public example';
          const input = edit('stdin_'+n,title+' · input',1024,2,false);
          const output = edit('stdout_'+n,title+' · expected output',1024,2,n===0);
          const issue = document.createElement('p');
          issue.className = 'error';
          issue.setAttribute('role','alert');
          block.append(issue);
          function validatePair() {
            const missing = (n === 0 || input.value.trim()) && !output.value.trim();
            const message = missing ? title+' needs an expected output.' : '';
            output.setCustomValidity(message);
            issue.hidden = !missing;
            issue.textContent = message;
            if (missing) block.open = true;
          }
          input.addEventListener('input', validatePair);
          output.addEventListener('input', validatePair);
          validatePair();
        }
      } else {
        q.choices.forEach((choice,j) => field(block,'Choice '+(j+1),choice,240,v => q.choices[j]=v));
        const label = document.createElement('label');
        label.textContent = 'Correct answer';
        const select = document.createElement('select');
        select.required = true;
        select.add(new Option('Choose an answer','',false,!q.key));
        for (let j=1;j<=4;j++) select.add(new Option('Choice '+j,j,false,q.key===j));
        select.onchange = () => q.key=Number(select.value);
        label.append(select);
        block.append(label);
        flagOmission(block, select, 'Correct answer');
      }
      edit('explanation','Explanation',2000,3);
      section.append(block);
    });
    showIssues(section,item);
    if (previous) {
      previous.replaceWith(section);
      const target = section.querySelectorAll('details')[expanded] || status;
      target.scrollIntoView({block:'start'});
      notify(get('drafts').querySelector(':invalid,.problem:not([hidden])') ? repairNotice : 'Ready for review. Nothing is saved yet.');
    } else get('drafts').append(section);
    get('review').hidden = false;
  }
  const repairNotice = 'Drafts generated. Complete the highlighted fields before saving.';
  get('drafts').addEventListener('input', () => {
    if (get('notice').textContent === repairNotice && !get('drafts').querySelector(':invalid,.problem:not([hidden])'))
      notify('Ready for review. Nothing is published or saved yet.');
  });
  async function writeLessons() {
    get('partial').hidden = get('partial').disabled = true;
    while (lessons.length < spec.lesson_count) {
      const number = lessons.length+1;
      notify('Writing lesson '+number+' of '+spec.lesson_count+' and its quiz…');
      const lesson = await request('lesson',{...outline,number});
      lessons.push(lesson);
      showDraft(lesson);
    }
    const missing = get('drafts').querySelector('textarea:invalid, select:invalid, input:invalid');
    const problem = get('drafts').querySelector('.problem:not([hidden])');
    if (missing || problem) {
      notify(repairNotice,true);
      if (missing) missing.focus();
      else problem.scrollIntoView({block:'center'});
    } else notify('Ready for review. Nothing is published or saved yet.');
    get('save').disabled = false;
    if (!missing && !problem) get('notice').scrollIntoView({block:'start'});
  }
  get('brief').onsubmit = async event => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    setFormats();
    spec = {auto_repair:get('repair').checked,kinds:[...get('formats').querySelectorAll('select')].map(s=>s.value),topic:get('topic').value,level:Number(get('level').value),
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
      if (lessons.length) {
        get('partial').hidden = get('partial').disabled = false;
        get('partial').textContent = 'Save only the first '+lessons.length+' of '+spec.lesson_count+' lessons';
      }
      notify('Lesson '+(lessons.length+1)+' failed. '+e.message+
        (lessons.length ? ' Retry above or save the completed lessons below.' : ''),true);
    } finally { busy = false; }
  };
  get('review').onsubmit = async event => {
    event.preventDefault();
    const partial = lessons.length < spec.lesson_count;
    if (busy || !lessons.length || (partial && event.submitter !== get('partial'))) return;
    if (partial && !confirm('Save only the completed lessons and leave this page? You can add the remaining lessons later.')) return;
    busy = true;
    lock('review');
    try {
      for (const [i,item] of lessons.entries()) {
        if (await checkLesson(get('drafts').children[i],item))
          throw Error('Lesson '+(i+1)+' needs corrections. Review the highlighted questions.');
      }
      const result = await request('save',{title:outline?.title, lessons, lesson_count:lessons.length});
      saved = true;
      location.assign(result.url);
    } catch (e) {
      lock('review',false);
      get('save').disabled = partial;
      get('partial').disabled = !partial;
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
