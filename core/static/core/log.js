const api = {
  async get(path) { const r = await fetch(path); if (!r.ok) throw new Error(`GET ${path} ${r.status}`); return r.json(); },
  async post(path, body) {
    const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrf() }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(`POST ${path} ${r.status}`);
    return r.json();
  },
  async patch(path, body) {
    const r = await fetch(path, { method: 'PATCH', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrf() }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(`PATCH ${path} ${r.status}`);
    return r.json();
  },
  async del(path) {
    const r = await fetch(path, { method: 'DELETE', headers: { 'X-CSRFToken': getCsrf() } });
    if (!r.ok && r.status !== 204) throw new Error(`DELETE ${path} ${r.status}`);
  }
};

function getCsrf() {
  const name = 'csrftoken=';
  const parts = document.cookie ? document.cookie.split(';') : [];
  for (let c of parts) { c = c.trim(); if (c.startsWith(name)) return decodeURIComponent(c.slice(name.length)); }
  return '';
}

let editingMealId = null; // when set, meal dialog edits an existing meal
let calendarSummary = {}; // stores which days have meals, feelings, stools

const dayPanelEl = document.getElementById('dayPanel');
const dayPanelTitleEl = document.getElementById('dayPanelTitle');
const logDayPanelEl = document.getElementById('dayItemsList');
const todayBtn = document.getElementById('todayBtn');
const toggleSidebarBtn = document.getElementById('toggleSidebar');

todayBtn?.addEventListener('click', () => {
  const now = new Date();
  const todayStr = toDateStr(now.getFullYear(), now.getMonth(), now.getDate());
  // Use the same function as homepage to put current month at top
  if (window.scrollToDate) {
    window.scrollToDate(todayStr);
  }
  if (window.selectDay) {
    window.selectDay(todayStr);
  }
});
toggleSidebarBtn?.addEventListener('click', () => {
  const layoutEl = document.querySelector('.layout');
  layoutEl?.classList.toggle('sidebar-collapsed');
});

// Load calendar summary data
async function loadCalendarSummary() {
  try {
    calendarSummary = await api.get('/api/calendar/summary');
    // Make it available globally for app.js
    window.calendarSummary = calendarSummary;
  } catch (error) {
    console.error('Failed to load calendar summary:', error);
    calendarSummary = {};
    window.calendarSummary = {};
  }
}

function toDateStr(y, m, d) { return `${y}-${String(m+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`; }
function daysInMonth(y, m) { return new Date(y, m+1, 0).getDate(); }
function weekdayIndex(y, m, d) { const js = new Date(y, m, d).getDay(); return (js + 6) % 7; }
function formatDate(dateStr) {
  const [y,m,d] = dateStr.split('-').map(Number);
  const months = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const teen = d % 100; const last = d % 10; let suf = 'th';
  if (!(teen>=11 && teen<=13)) { if (last===1) suf='st'; else if (last===2) suf='nd'; else if (last===3) suf='rd'; }
  return `${months[m-1]} ${d}${suf}, ${y}`;
}

// Tooltip (same behavior as home calendar)
const tooltipEl = document.createElement('div');
tooltipEl.className = 'tooltip';
tooltipEl.style.display = 'none';
document.body.appendChild(tooltipEl);
function showTooltip(html, x, y, position = 'below') {
  tooltipEl.innerHTML = html;
  if (position === 'above') {
    tooltipEl.style.left = Math.min(x + 12, window.innerWidth - 340) + 'px';
    tooltipEl.style.top = Math.max(y - 60, 10) + 'px';
  } else {
    tooltipEl.style.left = Math.min(x + 12, window.innerWidth - 340) + 'px';
    tooltipEl.style.top = Math.min(y + 12, window.innerHeight - 120) + 'px';
  }
  tooltipEl.style.display = 'block';
}
function hideTooltip() { tooltipEl.style.display = 'none'; }

// Function to refresh calendar indicators after data changes
async function refreshCalendarIndicators() {
  await loadCalendarSummary();
  // Let app.js handle calendar rendering - it will automatically update indicators
}

async function selectDay(dateStr) {
  dayPanelEl.classList.add('open');
  dayPanelTitleEl.textContent = `Log for ${formatDate(dateStr)}`;

  // Set the selected date in the global state
  if (window.state) {
    window.state.selectedDates.clear();
    window.state.selectedDates.add(dateStr);
    window.state.dayItemsDate = dateStr;

    // Update visual selection with retry logic
    document.querySelectorAll('.cell.day-active').forEach(el => el.classList.remove('day-active'));

    // Try to find the cell, with retry if not found
    let cell = document.querySelector(`[data-date="${dateStr}"]`);
    if (!cell) {
      // Wait a bit and try again
      setTimeout(() => {
        cell = document.querySelector(`[data-date="${dateStr}"]`);
        if (cell) {
          cell.classList.add('day-active');
        }
      }, 100);
    } else {
      cell.classList.add('day-active');
    }
  }

  await loadDay(dateStr);
}

async function loadDay(dateStr) {
  const [meals, feelings, stools, pills, summary] = await Promise.all([
    api.get(`/api/log/meals?date=${encodeURIComponent(dateStr)}`),
    api.get(`/api/log/feelings?date=${encodeURIComponent(dateStr)}`),
    api.get(`/api/log/stools?date=${encodeURIComponent(dateStr)}`),
    api.get(`/api/log/pills?date=${encodeURIComponent(dateStr)}`),
    api.get(`/api/log/summary?date=${encodeURIComponent(dateStr)}`)
  ]);
  renderDay(meals, feelings, stools, pills, summary?.totals);
}

async function updateMissingMacros(panelHeader, totals) {
  try {
    const response = await fetch('/api/user/targets');
    const targets = await response.json();

    if (targets && totals) {
      const missing = {
        calories: Math.max(0, (targets.target_calories || 0) - (totals.calories || 0)),
        carbs: Math.max(0, (targets.target_carbs || 0) - (totals.carbs || 0)),
        fat: Math.max(0, (targets.target_fat || 0) - (totals.fat || 0)),
        protein: Math.max(0, (targets.target_protein || 0) - (totals.protein || 0)),
        fiber: Math.max(0, (targets.target_fiber || 0) - (totals.fiber || 0))
      };

      const missingParts = [];
      if (missing.calories > 0) missingParts.push(`cal: -${missing.calories}`);
      if (missing.carbs > 0) missingParts.push(`C: -${missing.carbs}`);
      if (missing.fat > 0) missingParts.push(`F: -${missing.fat}`);
      if (missing.protein > 0) missingParts.push(`P: -${missing.protein}`);
      if (missing.fiber > 0) missingParts.push(`Fi: -${missing.fiber}`);

      if (missingParts.length > 0) {
        const missingMacros = ` | Missing: ${missingParts.join(', ')}`;
        const currentTitle = panelHeader.getAttribute('title');
        panelHeader.setAttribute('title', currentTitle + missingMacros);
      }
    }
  } catch (error) {
    console.error('Error fetching targets for missing macros:', error);
  }
}

function renderDay(meals, feelings, stools, pills, totals) {
  const div = document.createElement('div');
  div.className = 'log-day';

  div.innerHTML = `
    <div class="log-panel">
      <div class="panel-header" title="Current: ${totals ? `cal ${totals.calories}, C ${totals.carbs}, F ${totals.fat}, P ${totals.protein}, Fi ${totals.fiber}` : 'No data'}"><h2><span class="section-dot meal-dot"></span>Meals ${totals ? `(cal ${totals.calories}, C ${totals.carbs} F ${totals.fat} P ${totals.protein} Fi ${totals.fiber})` : ''}</h2></div>
      <div class="panel-contents">
        ${meals.map(renderMeal).join('')}
        <div class="add-item-link-container"><a href="#" id="addMealBtn" class="add-item-link">+ Add meal</a></div>
      </div>
    </div>
    <div class="log-panel">
      <div class="panel-header"><h2><span class="section-dot feeling-dot"></span>Feelings</h2></div>
      <div class="panel-contents">
        ${feelings.map(renderFeeling).join('')}
        <div class="add-item-link-container"><a href="#" id="addFeelingBtn" class="add-item-link">+ Add feeling</a></div>
      </div>
    </div>
    <div class="log-panel">
      <div class="panel-header"><h2><span class="section-dot stool-dot"></span>Stool</h2></div>
      <div class="panel-contents">
        ${stools.map(renderStool).join('')}
        <div class="add-item-link-container"><a href="#" id="addStoolBtn" class="add-item-link">+ Add stool</a></div>
      </div>
    </div>
    <div class="log-panel">
      <div class="panel-header"><h2><span class="section-dot pill-dot"></span>Pills</h2></div>
      <div class="panel-contents">
        ${pills.map(renderPill).join('')}
        <div class="add-item-link-container"><a href="#" id="addPillBtn" class="add-item-link">+ Add pill</a></div>
      </div>
    </div>
  `;
  logDayPanelEl.innerHTML = '';
  logDayPanelEl.appendChild(div);

  // Update missing macros after the div is created
  const panelHeader = div.querySelector('.panel-header');
  if (panelHeader && totals) {
    updateMissingMacros(panelHeader, totals);
  }
  hookButtons();
}

function renderMeal(m) {
  const totals = `cal ${Number(m.calories||0).toFixed(0)}, C ${Number(m.carbs||0).toFixed(1)} F ${Number(m.fat||0).toFixed(1)} P ${Number(m.protein||0).toFixed(1)} Fi ${Number(m.fiber||0).toFixed(1)}`;
  const foods = (m.foods||[]).map(f => {
    const qty = f.amount_text ? `${escapeHtml(f.amount_text)} ` : '';
    const line = `${qty}${escapeHtml(f.food_name)} ${f.weight_grams?`(${f.weight_grams}g)`:''}`;
    const hover = `cal ${fmt(f.calories)} C ${fmt(f.carbs)} F ${fmt(f.fat)} P ${fmt(f.protein)} Fi ${fmt(f.fiber)}`;
    return `<div class="sub">• <span class="meal-hover" data-hover="${hover}">${line}</span></div>`;
  }).join('');
  // Card with time; hover tooltip via custom tooltip; delete only on hover
  const originalAttr = escapeHtml(m.original_text||'');
  const timeAttr = m.time||'';
  return `<div class="card meal" data-id="${m.id}" data-time="${timeAttr}" data-original="${originalAttr}" data-hover="${totals}"><div class="row"><div class="title">Meal at ${formatTime(m.time)}</div><div class="actions"><button data-action="delete-meal" data-id="${m.id}" class="hidden-on-idle">Delete</button></div></div>${foods}</div>`;
}
function renderFeeling(f) { return `<div class="card feeling"><div class="row"><div class="title">${f.time||''} ${escapeHtml(f.type_name)}: ${f.intensity}/10</div></div></div>`; }
function renderStool(s) { return `<div class="card stool"><div class="row"><div class="title">${formatTime(s.time)} Bristol ${s.bristol}${s.urgency!=null?`, Urg ${s.urgency}`:''}${s.floats?' Floats':''}${s.fatty?' Fatty':''}${s.soft_tail?' Soft tail':''}${s.smell!=null?` Smell ${s.smell}/5`:''}</div><div class="actions"><button data-action="delete-stool" data-id="${s.id}">Delete</button></div></div></div>`; }
function renderPill(p) { return `<div class="card pill"><div class="row"><div class="title">${p.time||''} ${escapeHtml(p.pill_name)} ${p.dose?`(${escapeHtml(p.dose)})`:''}</div></div></div>`; }

function hookButtons() {
  document.getElementById('addMealBtn')?.addEventListener('click', async () => {
    openMealDialog();
  });
  document.getElementById('addFeelingBtn')?.addEventListener('click', async () => {
    openFeelingDialog();
  });
  document.getElementById('addStoolBtn')?.addEventListener('click', async () => {
    openStoolDialog();
  });
  document.getElementById('addPillBtn')?.addEventListener('click', async () => {
    openPillDialog();
  });

  // Delete actions (event delegation)
  logDayPanelEl.querySelectorAll('button[data-action="delete-stool"]').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      const id = e.currentTarget.getAttribute('data-id');
      await api.del(`/api/log/stools/${id}`);
      await loadDay(getCurrentDate());
      await refreshCalendarIndicators();
    });
  });
  logDayPanelEl.querySelectorAll('button[data-action="delete-meal"]').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      const id = e.currentTarget.getAttribute('data-id');
      await api.del(`/api/log/meals/${id}`);
      await loadDay(getCurrentDate());
      await refreshCalendarIndicators();
    });
  });

  // Custom tooltip for meal hover
  logDayPanelEl.querySelectorAll('.card.meal, .meal-hover').forEach(el => {
    el.addEventListener('mouseenter', (ev) => {
      const text = ev.currentTarget.getAttribute('data-hover') || ev.currentTarget.getAttribute('data-hover');
      if (!text) return;
      showTooltip(text, ev.clientX, ev.clientY, 'below');
    });
    el.addEventListener('mousemove', (ev) => {
      if (tooltipEl.style.display !== 'none') showTooltip(ev.currentTarget.getAttribute('data-hover'), ev.clientX, ev.clientY, 'below');
    });
    el.addEventListener('mouseleave', hideTooltip);
  });

  // Double-click to edit meal
  logDayPanelEl.querySelectorAll('.card.meal').forEach(el => {
    el.addEventListener('dblclick', () => {
      const id = el.getAttribute('data-id');
      const time = el.getAttribute('data-time') || nowHHMM();
      const original = el.getAttribute('data-original') || '';
      openEditMealDialog({ id, time, original_text: original });
    });
  });
}

function escapeHtml(s='') { return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;','\'':'&#39;'}[c])); }

// Initial setup will be done after functions are defined

function isToday(ds) {
  const now = new Date();
  const t = toDateStr(now.getFullYear(), now.getMonth(), now.getDate());
  return ds === t;
}

function formatTime(t) { if (!t) return ''; return t.slice(0,5); }
function fmt(v) { if (v==null || Number.isNaN(Number(v))) return '0'; return String(Number(v).toFixed(1)); }
function nowHHMM() { const d=new Date(); return `${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`; }

// ===== Modals =====
const mealDialog = document.getElementById('mealDialog');
const mealForm = document.getElementById('mealForm');
const mealTime = document.getElementById('mealTime');
const mealText = document.getElementById('mealText');
document.getElementById('cancelMeal')?.addEventListener('click', () => mealDialog.close());
mealForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const original_text = mealText.value.trim();
  const time = mealTime.value || null;
  const btn = document.getElementById('saveMeal');
  const prev = btn.textContent;
  btn.disabled = true; btn.textContent = 'Tracking…';
  let foods = [];
  if (original_text) {
    try { const parsed = await api.post('/api/log/parse-meal', { text: original_text }); foods = parsed.foods || []; } catch {}
  }
  if (editingMealId) {
    await api.patch(`/api/log/meals/${editingMealId}`, { time, original_text, foods });
  } else {
    await api.post('/api/log/meals', { date: getCurrentDate(), time, original_text, foods });
  }
  mealDialog.close();
  mealText.value = '';
  mealTime.value = '';
  await loadDay(getCurrentDate());
  await refreshCalendarIndicators();
  btn.disabled = false; btn.textContent = prev;
  editingMealId = null;
});
function openMealDialog() { editingMealId = null; mealTime.value = nowHHMM(); mealText.value = ''; mealDialog.showModal(); setTimeout(() => mealText?.focus(), 0); }
function openEditMealDialog(m) {
  editingMealId = m.id;
  mealTime.value = (m.time && m.time.length>=5) ? m.time.slice(0,5) : nowHHMM();
  mealText.value = m.original_text || '';
  mealDialog.showModal();
  setTimeout(() => mealText?.focus(), 0);
}

const feelingDialog = document.getElementById('feelingDialog');
const feelingForm = document.getElementById('feelingForm');
const feelingName = document.getElementById('feelingName');
const feelingTime = document.getElementById('feelingTime');
const feelingIntensity = document.getElementById('feelingIntensity');
document.getElementById('cancelFeeling')?.addEventListener('click', () => feelingDialog.close());
feelingForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  await api.post('/api/log/feelings', { date: getCurrentDate(), time: feelingTime.value||null, type_name: (feelingName.value||'').trim(), intensity: Number(feelingIntensity.value||'0') });
  feelingDialog.close();
  feelingName.value = '';
  feelingTime.value = '';
  feelingIntensity.value = '3';
  await loadDay(getCurrentDate());
  await refreshCalendarIndicators();
});
function openFeelingDialog() { feelingTime.value = nowHHMM(); feelingDialog.showModal(); }

const stoolDialog = document.getElementById('stoolDialog');
const stoolForm = document.getElementById('stoolForm');
const stoolTime = document.getElementById('stoolTime');
const stoolBristol = document.getElementById('stoolBristol');
const stoolUrgency = document.getElementById('stoolUrgency');
const stoolFloats = document.getElementById('stoolFloats');
const stoolFatty = document.getElementById('stoolFatty');
const stoolQuantity = document.getElementById('stoolQuantity');
const stoolSoftTail = document.getElementById('stoolSoftTail');
const stoolSmell = document.getElementById('stoolSmell');

// Helper function to get the current selected date or today's date
function getCurrentDate() {
  // Check if state is available and has selected dates
  if (window.state && window.state.selectedDates && window.state.selectedDates.size > 0) {
    return Array.from(window.state.selectedDates)[0];
  } else {
    // Fallback to today's date in YYYY-MM-DD format
    const today = new Date();
    return today.getFullYear() + '-' +
           String(today.getMonth() + 1).padStart(2, '0') + '-' +
           String(today.getDate()).padStart(2, '0');
  }
}
document.getElementById('cancelStool')?.addEventListener('click', () => stoolDialog.close());
stoolForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  await api.post('/api/log/stools', { date: getCurrentDate(), time: stoolTime.value||null, bristol: Number(stoolBristol.value||'4'), quantity: Number(stoolQuantity.value||'1'), urgency: stoolUrgency.value===''?null:Number(stoolUrgency.value), floats: stoolFloats.checked, fatty: stoolFatty.checked, soft_tail: stoolSoftTail.checked, smell: stoolSmell.value===''?null:Number(stoolSmell.value) });
  stoolDialog.close();
  stoolTime.value = '';
  stoolBristol.value = '4';
  stoolQuantity.value = '1';
  stoolUrgency.value = '';
  stoolFloats.checked = false;
  stoolFatty.checked = false;
  stoolSoftTail.checked = false;
  stoolSmell.value = '';
  await loadDay(getCurrentDate());
  await refreshCalendarIndicators();
});
function openStoolDialog() { stoolTime.value = nowHHMM(); stoolDialog.showModal(); }

const pillDialog = document.getElementById('pillDialog');
const pillForm = document.getElementById('pillForm');
const pillName = document.getElementById('pillName');
const pillDose = document.getElementById('pillDose');
const pillTime = document.getElementById('pillTime');
document.getElementById('cancelPill')?.addEventListener('click', () => pillDialog.close());
pillForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  await api.post('/api/log/pills', { date: getCurrentDate(), time: pillTime.value||null, pill_name: (pillName.value||'').trim(), dose: (pillDose.value||'').trim() });
  pillDialog.close();
  pillName.value = '';
  pillDose.value = '';
  pillTime.value = '';
  await loadDay(getCurrentDate());
  await refreshCalendarIndicators();
});
function openPillDialog() { pillTime.value = nowHHMM(); pillDialog.showModal(); }

// Export functions for use by app.js
window.loadDay = loadDay;
window.selectDay = selectDay;

// Initial setup - let app.js handle calendar rendering
// Load calendar summary and select today after app.js has rendered the calendar
setTimeout(async () => {
  await loadCalendarSummary();
  // Wait a bit more for calendar to be fully rendered
  setTimeout(() => {
    // Call the dots function after loading summary
    if (window.markCellsWithDatesAndFind) {
      window.markCellsWithDatesAndFind();
    }
  }, 200);
  const today = new Date();
  const todayStr = toDateStr(today.getFullYear(), today.getMonth(), today.getDate());

  // Calendar is already positioned at current year by renderCalendar()
  // No need for additional scrolling
  selectDay(todayStr);
}, 100);

