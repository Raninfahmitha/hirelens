// Small behaviours: mobile nav, skill chips, resume drop-zone + parse preview, status form, confirm dialogs.
(() => {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content;

  document.querySelector('.menu-btn')?.addEventListener('click', () => document.querySelector('.rail').classList.toggle('open'));

  document.querySelectorAll('form[data-confirm]').forEach(f =>
    f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

  // Skill suggestion chips append to the target text input
  document.querySelectorAll('[data-skill-target]').forEach(box => {
    const input = document.querySelector(box.dataset.skillTarget);
    box.querySelectorAll('button').forEach(btn => btn.addEventListener('click', () => {
      const have = input.value.split(',').map(s => s.trim()).filter(Boolean);
      if (!have.some(s => s.toLowerCase() === btn.dataset.skill.toLowerCase())) have.push(btn.dataset.skill);
      input.value = have.join(', ');
      input.dispatchEvent(new Event('input'));
    }));
  });

  // Resume upload: drag & drop + instant parse preview that pre-fills the candidate form
  const drop = document.querySelector('.drop');
  if (drop) {
    const file = drop.querySelector('input[type=file]'), msg = drop.querySelector('.drop-msg');
    ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
    ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
    drop.addEventListener('drop', e => { file.files = e.dataTransfer.files; file.dispatchEvent(new Event('change')); });
    const set = (id, val) => { const el = document.getElementById(id); if (el && val && !el.value) el.value = val; };
    file.addEventListener('change', async () => {
      if (!file.files[0]) return;
      msg.textContent = 'Reading ' + file.files[0].name + '…';
      const fd = new FormData(); fd.append('resume', file.files[0]);
      try {
        const r = await fetch(drop.dataset.parseUrl, { method: 'POST', body: fd, headers: { 'X-CSRFToken': csrf } });
        const d = await r.json();
        if (!r.ok) { msg.textContent = d.error || 'Could not parse this file.'; return; }
        set('name', d.name); set('email', d.email); set('phone', d.phone);
        if (d.experience_years) set('experience_years', d.experience_years);
        if (d.highest_degree) { const s = document.getElementById('education'); if (s && !s.value) s.value = d.highest_degree; }
        const sk = document.getElementById('skills');
        if (sk && d.skills.length) { const have = sk.value.split(',').map(x => x.trim()).filter(Boolean); sk.value = [...new Set([...have, ...d.skills])].join(', '); }
        msg.innerHTML = `Parsed <b>${file.files[0].name}</b>: ${d.skills.length} skills, ${d.education.length} degree(s), `
          + `${d.experience_years || 0} yrs experience. Review the pre-filled fields below.`;
      } catch { msg.textContent = 'Upload failed. You can still fill the form manually.'; }
    });
  }

  // Status change form: reveal interview fields only when relevant
  const sel = document.getElementById('status-select');
  if (sel) {
    const iv = document.getElementById('interview-fields');
    const sync = () => iv.classList.toggle('d-none', sel.value !== 'Interview Scheduled');
    sel.addEventListener('change', sync); sync();
  }
})();
