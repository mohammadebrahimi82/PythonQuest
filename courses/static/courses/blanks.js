for (const widget of document.querySelectorAll('.blanks')) {
  const slots = [...widget.querySelectorAll('.slot')];
  const value = slot => slot.nextElementSibling.value;
  const status = widget.querySelector('[role=status]');
  let active, dragged, ghost;
  function select(slot) {
    active = slot;
    slots.forEach((s,i) => {
      s.classList.toggle('active',s === slot);
      s.classList.toggle('filled',Boolean(value(s)));
      s.setAttribute('aria-pressed',String(s === slot));
      s.setAttribute('aria-label','Blank '+(i+1)+': '+(value(s)||'empty'));
      s.textContent = value(s) || i+1;
    });
    status.textContent = slots.filter(value).length + ' of ' + slots.length + ' filled';
  }
  function place(slot,tile) {
    slot.nextElementSibling.value = tile.textContent;
    const start = slots.indexOf(slot)+1;
    select([...slots.slice(start), ...slots.slice(0,start)].find(s=>!value(s)) || slot);
  }
  function endDrag() {
    ghost?.remove();
    ghost = dragged = null;
    slots.forEach(s=>s.classList.remove('over'));
  }
  slots.forEach(slot => {
    slot.onclick = () => select(slot);
    slot.ondragover = e => {
      if (dragged) { e.preventDefault(); slot.classList.add('over'); }
    };
    slot.ondragleave = () => slot.classList.remove('over');
    slot.ondrop = e => {
      e.preventDefault();
      if (dragged) place(slot,dragged);
      endDrag();
    };
  });
  for (const tile of widget.querySelectorAll('.tile')) {
    let handledTouch = false;
    tile.onclick = ev => { if (!handledTouch || ev.detail === 0) place(active,tile); };
    tile.ondragstart = e => {
      dragged = tile;
      e.dataTransfer.setData('text/plain',tile.textContent);
      e.dataTransfer.effectAllowed = 'copy';
    };
    tile.ondragend = endDrag;
    // Touch devices do not consistently dispatch native drag events.
    tile.onpointerdown = e => {
      handledTouch = false;
      if (e.pointerType === 'mouse' || !e.isPrimary) return;
      e.preventDefault();
      tile.setPointerCapture(e.pointerId);
      const target = ev => document.elementFromPoint(ev.clientX,ev.clientY);
      tile.onpointermove = ev => {
        if (!ghost && Math.hypot(ev.clientX-e.clientX,ev.clientY-e.clientY)<7) return;
        if (!ghost) {
          ghost = document.createElement('span');
          ghost.className = 'blank-ghost';
          ghost.textContent = tile.textContent;
          document.body.append(ghost);
        }
        ghost.style.left = ev.clientX+'px';
        ghost.style.top = (ev.clientY-45)+'px';
        slots.forEach(s=>s.classList.toggle('over',s===target(ev)));
      };
      tile.onpointerup = ev => {
        if (ghost && slots.includes(target(ev))) place(target(ev),tile);
        if (!ghost) place(active,tile);
        handledTouch = true;
        endDrag();
        tile.onpointermove = null;
      };
      tile.onpointercancel = () => { endDrag(); tile.onpointermove = null; };
    };
  }
  widget.querySelector('.clear-slot').onclick = () => {
    active.nextElementSibling.value = '';
    select(active);
  };
  widget.closest('form')?.addEventListener('submit', e => {
    const empty = slots.find(s=>!value(s));
    if (empty && !e.defaultPrevented) {
      e.preventDefault();
      select(empty);
      empty.focus();
      status.textContent = 'Fill every blank before submitting.';
    }
  });
  select(slots[0]);
}
