// Chart.js helpers. Data arrives as JSON embedded in the page (same payload as /api/analytics).
const HL = (() => {
  const C = {     teal: '#36A6A0',
    tealSoft: '#75BDB7',
    navy: '#6683A5',
    amber: '#D5A65A',
    blue: '#7198CC',
    violet: '#A18BCB',
    green: '#69B58B',
    red: '#D77C78',
    grid: '#2B3745' };
  const CAT = [C.teal, C.navy, C.amber, C.blue, C.violet, C.green, C.red, '#7d8b99'];
  Chart.defaults.font.family = '"IBM Plex Sans", system-ui, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = '#A3AFBD';
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.plugins.legend.labels.boxWidth = 10;
  Chart.defaults.plugins.legend.labels.boxHeight = 10;
  Chart.defaults.plugins.tooltip.backgroundColor = '#202C3A';

  const axes = (horizontal, extra = {}) => {
    const cat = {
    grid: { display: false },
    border: { color: '#354252' },
    ticks: { color: '#A3AFBD' }
};

const val = {
    beginAtZero: true,
    grid: { color: C.grid },
    border: { display: false },
    ticks: { color: '#A3AFBD' },
    ...extra
};
    return horizontal ? { x: val, y: cat } : { x: cat, y: val };
  };
  const make = (id, type, labels, datasets, opts = {}) => {
    const el = document.getElementById(id); if (!el) return;
    const horizontal = opts.horizontal;
    return new Chart(el, { type, data: { labels, datasets },
      options: { indexAxis: horizontal ? 'y' : 'x', scales: type === 'doughnut' ? {} : axes(horizontal, opts.valueAxis),
        plugins: { legend: { display: datasets.length > 1 || type === 'doughnut', position: type === 'doughnut' ? 'bottom' : 'top', align: 'end' } },
        ...(opts.extra || {}) } });
  };
  const bar = (id, rows, label, k, v, color = C.teal, opts = {}) =>
    make(id, 'bar', rows.map(r => r[k]), [{ label, data: rows.map(r => r[v]), backgroundColor: color, borderRadius: 3, maxBarThickness: 34 }], opts);

  return {
    data: () => JSON.parse(document.getElementById('data').textContent),
    trend(id, m) {
      make(id, 'bar', m.map(r => r.month), [
        { label: 'Applications', data: m.map(r => r.applications), backgroundColor: '#b9d9de', borderRadius: 3, order: 3 },
        { label: 'Shortlisted', type: 'line', data: m.map(r => r.shortlisted), borderColor: C.blue, backgroundColor: C.blue, tension: .3, pointRadius: 2.5, order: 2 },
        { label: 'Hires', type: 'line', data: m.map(r => r.hires), borderColor: C.green, backgroundColor: C.green, tension: .3, pointRadius: 3, order: 1 }]);
    },
    analyticsPage(d) {
      if (d.empty) return;
      const g = d.demographics;
      make('gender', 'doughnut', g.gender.map(r => r.gender), [{ data: g.gender.map(r => r.applications), backgroundColor: [C.teal, C.amber, '#7d8b99'], borderWidth: 2 }], { extra: { cutout: '62%' } });
      bar('education', g.education, 'Applications', 'education', 'applications', C.teal);
      make('experience', 'bar', g.experience.map(r => r.label), [{ label: 'Candidates', data: g.experience.map(r => r.count), backgroundColor: C.navy, borderRadius: 3 }]);
      bar('city', g.city, 'Applications', 'city', 'applications', C.teal);
      make('roles-chart', 'bar', d.roles.map(r => r.title), [
        { label: 'Applications', data: d.roles.map(r => r.applications), backgroundColor: '#b9d9de', borderRadius: 3 },
        { label: 'Shortlisted', data: d.roles.map(r => r.shortlisted), backgroundColor: C.blue, borderRadius: 3 },
        { label: 'Selected', data: d.roles.map(r => r.selected), backgroundColor: C.green, borderRadius: 3 }]);
      bar('sources-chart', d.sources, 'Selection rate (%)', 'source', 'selection_rate', C.green, { horizontal: true });
      bar('supply', d.skills.supply, 'Candidates', 'skill', 'candidates', C.teal, { horizontal: true });
      const dem = d.skills.demand.slice(0, 12);
      make('demand', 'bar', dem.map(r => r.skill), [
        { label: 'Mandatory', data: dem.map(r => r.mandatory_for), backgroundColor: C.navy, borderRadius: 3 },
        { label: 'Preferred', data: dem.map(r => r.jobs_requiring - r.mandatory_for), backgroundColor: C.tealSoft, borderRadius: 3 }],
        { horizontal: true, extra: { scales: { x: { stacked: true, beginAtZero: true, grid: { color: C.grid }, border: { display: false }, ticks: { precision: 0 } }, y: { stacked: true, grid: { display: false } } } } });
      this.trend('trend', d.monthly);
      const t = d.time_to_hire;
      bar('tth-hist', t.histogram, 'Hires', 'label', 'count', C.navy);
      bar('tth-role', t.by_title, 'Avg days', 'title', 'avg_days', C.teal, { horizontal: true });
      bar('tth-source', t.by_source, 'Avg days', 'source', 'avg_days', C.amber, { horizontal: true });
    }
  };
})();
