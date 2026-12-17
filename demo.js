const el = (id) => document.getElementById(id);

async function request(path, method = 'GET') {
  const response = await fetch(path, { method });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`);
  return data;
}

function onClick(button, action) {
  button.onclick = async () => {
    el('error').textContent = '';
    button.disabled = true;
    try { await action(); }
    catch (error) { el('error').textContent = error.message; }
    finally { button.disabled = false; }
  };
}

if (el('start')) {
  onClick(el('start'), async () => {
    const { link } = await request('/tasks', 'POST');
    location.assign(link.url);
  });
} else {
  const task = location.pathname.split('/')[2];
  const endpoint = `/tasks/${task}`;
  const receiptKey = `idv-demo:${task}:last-callback`;
  const next = el('next');
  const fail = el('fail');
  let snapshot;

  el('task').textContent = task;

  function render() {
    const { state, can_verify, can_simulate_failure, result } = snapshot;
    const receipt = localStorage.getItem(receiptKey);
    const done = state === 'completed';
    const stopped = ['failed', 'cancelled'].includes(state);
    // These are API receipts, not proof the worker has processed the events.
    const failure = receipt?.endsWith('-failed');
    const uploaded = done || receipt === 'upload';
    const verified = uploaded || ['verification', 'upload-failed'].includes(receipt) || !can_verify;
    el('created').hidden = false;
    el('verified').hidden = !verified;
    el('uploaded').hidden = !uploaded;
    el('failure-receipt').hidden = !failure;
    if (failure) el('failure-receipt').textContent = receipt === 'upload-failed'
      ? 'Document upload failure callback received.' : 'Verification failure callback received.';
    el('completed').hidden = !done;
    if (done) el('result').textContent = result.status;
    el('status').textContent = stopped ? `Workflow ${state}.`
      : (uploaded || failure) && !done ? 'Waiting for the workflow to finish…' : '';

    next.hidden = uploaded || stopped || !!failure;
    fail.hidden = next.hidden || !can_simulate_failure;
    if (next.hidden) return;
    const callback = verified ? 'upload' : 'verification';
    next.textContent = verified ? 'Confirm document upload' : 'Send verification callback';
    fail.textContent = verified ? 'Simulate upload failure' : 'Simulate verification failure';
    async function send(failed) {
      next.disabled = fail.disabled = true;
      try {
        await request(`${endpoint}/${callback}${failed ? '?fail=true' : ''}`, 'POST');
        localStorage.setItem(receiptKey, failed ? `${callback}-failed` : callback);
        render();
        await refresh();
      } finally {
        next.disabled = fail.disabled = false;
      }
    }
    onClick(next, () => send(false));
    onClick(fail, () => send(true));
  }

  async function refresh() {
    if (['completed', 'failed', 'cancelled'].includes(snapshot?.state)) return;
    try {
      snapshot = await request(endpoint);
      render();
    } catch (error) {
      el('error').textContent = error.message;
    }
  }

  refresh();
  setInterval(refresh, 1000);
}
