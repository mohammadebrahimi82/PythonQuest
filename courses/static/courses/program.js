for (const panel of document.querySelectorAll('.program')) {
  const button = panel.querySelector('.run');
  const consoleBox = panel.querySelector('.console');
  const source = panel.querySelector('.source');
  const input = panel.querySelector('.stdin');
  const debug = panel.querySelector('.debug');
  function resetDebug() {
    if (!debug) return;
    debug.disabled = true;
    delete debug.dataset.receipt;
  }
  let revision = 0;
  for (const field of [source, input]) {
    field.addEventListener('input', () => {
      revision++;
      resetDebug();
      consoleBox.textContent = 'Run again to see updated output.';
      consoleBox.classList.remove('failed');
    });
  }
  button.onclick = async () => {
    const request = revision;
    button.disabled = true;
    resetDebug();
    consoleBox.textContent = 'Running…';
    consoleBox.classList.remove('failed');
    try {
      const response = await fetch(panel.dataset.endpoint, {
        method: 'POST',
        headers: {'X-CSRFToken': panel.dataset.token},
        body: new URLSearchParams({source: source.value, stdin: input.value, question: debug?.dataset.question || ""}),
        signal: AbortSignal.timeout(30000)
      });
      const result = await response.json();
      if (request === revision) {
        if (debug && result.debug) {
          debug.dataset.receipt = result.debug;
          debug.disabled = false;
        }
        consoleBox.classList.toggle('failed', !result.ok);
        consoleBox.textContent = result.output || 'Program finished without output.';
      }
    } catch {
      if (request === revision) consoleBox.textContent = 'Unable to run. Check your connection and sign-in.';
    } finally {
      button.disabled = false;
    }
  };
}
