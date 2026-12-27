(() => {
  const bank = document.getElementById('id_bank');
  const box = document.getElementById('id_sentence');
  const options = document.getElementById('insert-options');
  const solution = document.getElementById('solution');
  const labels = () => bank.value.split('\n').map(x => x.trim()).filter(Boolean);
  function preview() {
    const values = labels();
    solution.textContent = box.value.replace(/\[\[([\d, ]+)\]\]/g, (_, ids) =>
      ids.split(',').map(n => values[Number(n)-1] ?? '?').join(' / ')) || 'Your completed example will appear here.';
  }
  function update() {
    options.replaceChildren();
    labels().forEach((v,i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = (i+1) + ' · ' + v;
      b.onclick = () => {
        box.setRangeText('[['+(i+1)+']]',box.selectionStart,box.selectionEnd,'end');
        box.focus();
        preview();
      };
      options.append(b);
    });
    preview();
  }
  bank.oninput = update;
  box.oninput = preview;
  update();
})();
