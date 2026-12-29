// ── Cookie, CSRF & XSS Helpers ───────────────────────────────────────────────
function cwGetCookie(name) {
    var cookies = document.cookie ? document.cookie.split('; ') : [];
    for (var i = 0; i < cookies.length; i++) {
        var idx = cookies[i].indexOf('=');
        if (idx !== -1 && cookies[i].slice(0, idx) === name) {
            return decodeURIComponent(cookies[i].slice(idx + 1));
        }
    }
    return '';
}

async function cwGetCsrfToken() {
    var token = cwGetCookie('csrf_token');
    if (token) return token;
    try {
        var res = await fetch('/api/auth/csrf-token', { credentials: 'include' });
        if (res.ok) {
            var data = await res.json();
            return data.csrf_token || cwGetCookie('csrf_token') || '';
        }
    } catch (e) {}
    return cwGetCookie('csrf_token') || '';
}

function cwEscapeHtml(value) {
    return String(value == null ? '' : value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function cwExtractErrorMessage(data, fallback) {
    if (!data || typeof data !== 'object') return fallback || 'Request failed.';
    if (data.error && typeof data.error === 'object' && data.error.message) {
        return String(data.error.message);
    }
    if (typeof data.message === 'string' && data.message.trim()) {
        return data.message;
    }
    if (typeof data.error === 'string' && data.error.trim()) {
        return data.error;
    }
    return fallback || 'Request failed.';
}

async function cwApiRequest(url, options) {
    const opts = Object.assign({}, options || {});
    const method = (opts.method || 'GET').toUpperCase();
    const isSameOrigin = typeof url === 'string' && url.startsWith('/');
    if (!isSameOrigin) {
        throw new Error('cwApiRequest only supports same-origin relative URLs');
    }

    const headers = Object.assign({}, opts.headers || {});
    if (opts.body !== undefined && typeof opts.body !== 'string' && !(opts.body instanceof FormData)) {
        headers['Content-Type'] = headers['Content-Type'] || 'application/json';
        opts.body = JSON.stringify(opts.body);
    }
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && !headers['X-CSRF-Token']) {
        const csrf = await cwGetCsrfToken();
        if (csrf) headers['X-CSRF-Token'] = csrf;
    }

    opts.method = method;
    opts.credentials = 'include';
    opts.headers = headers;

    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    let timer = null;
    if (controller && !opts.signal) {
        opts.signal = controller.signal;
        timer = setTimeout(function () { controller.abort(); }, opts.timeoutMs || 20000);
    }
    try {
        const res = await fetch(url, opts);
        if (handleAuthError(res)) {
            throw new Error('Session expired. Please log in again.');
        }
        const ct = res.headers.get('content-type') || '';
        if (opts.responseType === 'blob' || ct.includes('application/pdf')) {
            if (!res.ok) throw new Error('Failed to download file (' + res.status + ')');
            return { ok: true, status: res.status, blob: await res.blob(), response: res };
        }
        const data = ct.includes('application/json') ? await res.json().catch(() => ({})) : {};
        if (!res.ok) {
            const msg = cwExtractErrorMessage(data, 'Request failed (' + res.status + ')');
            const err = new Error(msg);
            err.status = res.status;
            err.data = data;
            throw err;
        }
        return { ok: true, status: res.status, data: data, response: res };
    } finally {
        if (timer) clearTimeout(timer);
    }
}

// ── Session Validation: clear stale session state and redirect to login ───────
// On every page that loads script.js, validate the httpOnly session cookie
// against the server. If the session is expired, revoked, or invalid (401),
// redirect to the login page immediately.
(function validateSession() {
    fetch('/api/auth/me', {
        credentials: 'include'
    })
        .then(function(res) {
            if (res.status === 401) {
                localStorage.removeItem('userEmail');
                var path = window.location.pathname;
                if (!path.endsWith('login.html') && !path.endsWith('signup.html') && !path.endsWith('splash.html') && !path.endsWith('forgot_password.html')) {
                    window.location.replace('login.html');
                }
            }
        })
        .catch(function() { /* network error — leave page */ });
})();

// ── Global 401 handler helper (does not redirect on 403 authorization errors) ─
function handleAuthError(response) {
    if (response && response.status === 401) {
        localStorage.removeItem('userEmail');
        window.location.replace('login.html');
        return true;
    }
    return false;
}

// ── Profile Dropdown: escape navbar stacking context ─────────────────────────
// backdrop-filter on .navbar creates a stacking context that traps position:fixed
// children. Moving #profile_dropdown to <body> at runtime fixes this globally.
(function () {
    function initDropdownEscape() {
        const profileIcon = document.getElementById('profile_icon');
        const profileDropdown = document.getElementById('profile_dropdown');
        if (!profileDropdown || !profileIcon) return;

        // Move to <body> so it is no longer inside the navbar stacking context
        if (profileDropdown.parentElement !== document.body) {
            document.body.appendChild(profileDropdown);
        }

        // Recalculate fixed position each time the icon is clicked (capture phase
        // fires before the page's own onclick handler, so position is set first)
        function positionDropdown() {
            const rect = profileIcon.getBoundingClientRect();
            const w = Math.min(280, window.innerWidth - 20);
            let left = rect.right - w;
            left = Math.max(8, Math.min(left, window.innerWidth - w - 8));
            profileDropdown.style.setProperty('position', 'fixed', 'important');
            profileDropdown.style.setProperty('top', (rect.bottom + 8) + 'px', 'important');
            profileDropdown.style.setProperty('left', left + 'px', 'important');
            profileDropdown.style.setProperty('right', 'auto', 'important');
            profileDropdown.style.setProperty('width', w + 'px', 'important');
            profileDropdown.style.setProperty('z-index', '2147483647', 'important');
            profileIcon.setAttribute('aria-expanded', 'true');
        }
        if (!profileIcon.hasAttribute('tabindex')) profileIcon.setAttribute('tabindex', '0');
        if (!profileIcon.hasAttribute('role')) profileIcon.setAttribute('role', 'button');
        profileIcon.setAttribute('aria-haspopup', 'true');
        profileIcon.setAttribute('aria-expanded', 'false');
        profileIcon.addEventListener('click', positionDropdown, true);
        profileIcon.addEventListener('keydown', function (e) {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                profileIcon.click();
            }
        });

        // Escape-key dismissal & keyboard focus return
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && profileDropdown.style.display === 'block') {
                profileDropdown.style.display = 'none';
                profileIcon.setAttribute('aria-expanded', 'false');
                profileIcon.focus();
            }
        });

        // Also reposition on window resize while open
        window.addEventListener('resize', function () {
            if (profileDropdown.style.display === 'block') positionDropdown();
        });
    }

    function initActiveNav() {
        const current = (window.location.pathname.split('/').pop() || 'index.html').toLowerCase();
        document.querySelectorAll('.navbar a, nav a').forEach(function (a) {
            const href = (a.getAttribute('href') || '').split('?')[0].split('#')[0].split('/').pop().toLowerCase();
            if (href && href === current) {
                a.classList.add('cw-nav-active');
                a.setAttribute('aria-current', 'page');
            }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { initDropdownEscape(); initActiveNav(); });
    } else {
        initDropdownEscape();
        initActiveNav();
    }
})();

// ── Shared Alert & Loading Helpers ───────────────────────────────────────────
function cwShowAlert(container, message, type) {
    if (!container) return;
    const kind = (type === 'success' || type === 'error' || type === 'warning') ? type : 'info';
    container.className = 'cw-alert cw-alert-' + kind;
    container.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    container.setAttribute('aria-live', 'polite');
    container.textContent = String(message == null ? '' : message);
}

function cwSetLoading(button, isLoading, loadingText) {
    if (!button) return;
    if (isLoading) {
        if (!button.dataset.cwOrigText) button.dataset.cwOrigText = button.textContent;
        button.disabled = true;
        button.setAttribute('aria-busy', 'true');
        if (loadingText) button.textContent = loadingText;
    } else {
        button.disabled = false;
        button.removeAttribute('aria-busy');
        if (button.dataset.cwOrigText) button.textContent = button.dataset.cwOrigText;
    }
}
// ─────────────────────────────────────────────────────────────────────────────

// ── Theme Toggle ─────────────────────────────────────────────────────────────
(function () {
    // Apply theme immediately to avoid flash
    const _saved = localStorage.getItem('cw-theme') || 'dark';
    if (_saved === 'light') document.body.classList.add('light-mode');

    function applyTheme(mode) {
        document.body.classList.toggle('light-mode', mode === 'light');
        const btn = document.getElementById('theme-toggle-btn');
        if (btn) {
            btn.textContent = mode === 'light' ? '🌙 Switch to Dark Mode' : '☀️ Switch to Light Mode';
        }
    }

    function injectToggleBtn() {
        if (document.getElementById('theme-toggle-btn')) return;
        // Find the profile dropdown actions container
        const actions = document.querySelector('#profile_dropdown .profile-actions');
        if (!actions) return;

        const saved = localStorage.getItem('cw-theme') || 'dark';
        applyTheme(saved);

        // Create a divider
        const divider = document.createElement('div');
        divider.style.cssText = 'height:1px;background:rgba(130,170,245,0.18);margin:8px 0;';

        // Create the toggle button styled like the other dropdown buttons
        const btn = document.createElement('button');
        btn.id = 'theme-toggle-btn';
        btn.textContent = saved === 'light' ? '🌙 Switch to Dark Mode' : '☀️ Switch to Light Mode';
        btn.addEventListener('click', function () {
            const next = document.body.classList.contains('light-mode') ? 'dark' : 'light';
            localStorage.setItem('cw-theme', next);
            applyTheme(next);
        });

        // Insert divider + button before the Close button
        const closeBtn = actions.querySelector('#closeProfileBtn, .close-profile-btn');
        if (closeBtn) {
            actions.insertBefore(btn, closeBtn);
            actions.insertBefore(divider, btn);
        } else {
            actions.appendChild(divider);
            actions.appendChild(btn);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', injectToggleBtn);
    } else {
        injectToggleBtn();
    }
})();
// ─────────────────────────────────────────────────────────────────────────────

function showRecommendation(type) {
    let resultBox = document.getElementById("result");
    resultBox.style.display = "block";
    if (type === "stem") {
        resultBox.innerHTML = `
            <h3>Top Suggestion</h3>
            <p><b>Engineering, Data Science</b> — Build projects, practice mathematics.</p>
        `;
    } else {
        resultBox.innerHTML = `
            <h3>Top Suggestion</h3>
            <p><b>Design (B.Des) / Content Creation</b> — Build portfolio, improve visual design.</p>
        `;
    }
}

// Scout AI Chat logic
// LOAD SURVEY QUESTIONS
async function loadSurvey(category) {
    const surveyBox = document.getElementById("surveyBox");
    surveyBox.style.display = "block";
    surveyBox.innerHTML = "<h3>Loading questions...</h3>";

    const res = await fetch(`/survey/${category}`);
    const data = await res.json();

    let html = `<h2>${data.category} Survey</h2>`;

    data.questions.forEach(q => {
        html += `
            <p><b>${q.q}</b></p>
            <div class="scale-group" id="scale${q.id}">
                ${[1,2,3,4,5].map(num => `
                    <label>
                        <input type="radio" name="q${q.id}" value="${num}" ${num===3?'checked':''}>
                        ${num}
                    </label>
                `).join('')}
            </div>
        `;
    });

    html += `<button class="btn" onclick="submitSurvey('${data.category}')">Get Recommendations</button>`;

    surveyBox.innerHTML = html;
}

// SUBMIT SURVEY ANSWERS
async function submitSurvey(category) {
    let answers = [];
    // Collect answers for all rendered questions (not capped at 10)
    let i = 1;
    while (document.getElementsByName("q" + i).length > 0) {
      let radios = document.getElementsByName("q" + i);
      let selected = Array.from(radios).find(r => r.checked);
      answers.push(selected ? parseInt(selected.value) : 3);
      i++;
    }

    // Get user survey data from localStorage
    let userSurvey = {};
    try {
      userSurvey = JSON.parse(localStorage.getItem('userSurvey')) || {};
    } catch (e) { userSurvey = {}; }

    const resultBox = document.getElementById("resultBox");
    resultBox.style.display = "block";
    resultBox.innerHTML = "<h3>Analyzing...</h3>";

    // Send both quiz answers and user survey data to backend
    const _recHeaders = { "Content-Type": "application/json" };
    const _recCsrf = await cwGetCsrfToken();
    if (_recCsrf) _recHeaders["X-CSRF-Token"] = _recCsrf;
    const res = await fetch("/recommend", {
        method: "POST",
        credentials: "include",
        headers: _recHeaders,
        body: JSON.stringify({ category: category, answers: answers, userSurvey: userSurvey })
    });

    // Handle authentication errors
    if (handleAuthError(res)) return;
    const data = await res.json();

    // Defensive rendering for all lists
    const rec = data.recommendations || {};
    const careers = Array.isArray(rec.careers) ? rec.careers : [];
    const skills = Array.isArray(rec.skills) ? rec.skills : [];
    const careerExams = (rec.career_exams && typeof rec.career_exams === 'object') ? rec.career_exams : {};
    const careerColleges = (rec.career_colleges && typeof rec.career_colleges === 'object') ? rec.career_colleges : {};
    const careerSkills = (rec.career_skills && typeof rec.career_skills === 'object') ? rec.career_skills : {};
    const careerInternships = (rec.career_internships && typeof rec.career_internships === 'object') ? rec.career_internships : {};
    const unis = Array.isArray(rec.universities) ? rec.universities : [];
    const interns = Array.isArray(rec.internships) ? rec.internships : [];


    // Category-aware fallbacks so Arts never shows Engineer etc.
    const catKey = (category || '').toUpperCase();
    const fallbacks = {
      STEM: { careers: 'Engineer', skills: 'Mathematics', exams: 'JEE', universities: 'IIT Bombay', internships: 'Siemens Internship' },
      ARTS: { careers: 'Designer', skills: 'Creative Vision', exams: 'NID', universities: 'NID Ahmedabad', internships: 'Design Studio Internship' },
      CREATIVE: { careers: 'Designer', skills: 'Creative Vision', exams: 'NID', universities: 'NID Ahmedabad', internships: 'Design Studio Internship' },
      MEDICAL: { careers: 'Doctor', skills: 'Clinical Diagnosis', exams: 'NEET UG', universities: 'AIIMS Delhi', internships: 'Hospital Clinical Internship' },
      FINANCE: { careers: 'Accountant', skills: 'Numeracy', exams: 'CA Foundation', universities: 'SRCC Delhi', internships: 'Bank Internship' }
    };
    const fb = fallbacks[catKey] || fallbacks['STEM'];

    function renderList(arr, type) {
      arr = Array.isArray(arr) ? arr.filter(x => x && x !== 'undefined' && x !== 'NaN' && x !== 'none' && x !== 'null') : [];
      if (!arr || arr.length === 0) {
        return `<ul><li>${fb[type] || 'Suggestion coming soon'}</li></ul>`;
      }
      return "<ul>" + arr.map(x => `<li>${x}</li>`).join("") + "</ul>";
    }

    // Build per-career grouped cards
    function renderCareerCards(careers, careerSkills, careerExams, careerColleges, careerInternships) {
      if (!careers || careers.length === 0) {
        return `<div class="career-card"><h3>${fb.careers}</h3><p>Details coming soon</p></div>`;
      }
      return careers.map((career, idx) => {
        const skList = (careerSkills[career] && careerSkills[career].length) ? careerSkills[career] : [fb.skills];
        const exList = (careerExams[career] && careerExams[career].length) ? careerExams[career] : [fb.exams];
        const colList = (careerColleges[career] && careerColleges[career].length) ? careerColleges[career] : [fb.universities];
        const intList = (careerInternships[career] && careerInternships[career].length) ? careerInternships[career] : [fb.internships];
        const badge = idx === 0 ? '<span class="top-pick-badge">★ Top Pick</span>' : '';
        return `
          <div class="career-card">
            <div class="career-card-header">
              <h3>${cwEscapeHtml(career)} ${badge}</h3>
            </div>
            <div class="career-card-body">
              <div class="career-section">
                <h4>🎯 Required Skills</h4>
                <ul>${skList.map(s => `<li>${cwEscapeHtml(s)}</li>`).join('')}</ul>
              </div>
              <div class="career-section">
                <h4>📝 Competitive Exams</h4>
                <ul>${exList.map(e => `<li>${cwEscapeHtml(e)}</li>`).join('')}</ul>
              </div>
              <div class="career-section">
                <h4>🏛️ Best Colleges</h4>
                <ul>${colList.map(c => `<li>${cwEscapeHtml(c)}</li>`).join('')}</ul>
              </div>
              <div class="career-section">
                <h4>💼 Internship Opportunities</h4>
                <ul>${intList.map(i => `<li>${cwEscapeHtml(i)}</li>`).join('')}</ul>
              </div>
            </div>
          </div>`;
      }).join('');
    }

    // Show detailed, precise recommendations
    // Defensive: fallback for undefined/null/NaN
    function safeText(val, fallback) {
        if (val === undefined || val === null || val === '' || val === 'undefined' || val === 'none' || val === 'null' || val === 'NaN') return cwEscapeHtml(fallback);
        if (typeof val === 'number' && (isNaN(val) || !isFinite(val))) return cwEscapeHtml(fallback);
        return cwEscapeHtml(val);
    }
    const safeCategory = safeText(data.category, 'Career');
    let safeCareers = Array.isArray(careers) && careers.length > 0 ? careers : [fb.careers];
    let topCareer = safeCareers[0];
    localStorage.setItem('recommendedTopCareer', topCareer);
    localStorage.setItem('lastTopCareer', topCareer);
    // Show strength as related to top career
    let safeStrength = safeText(data.strength, `Potential for ${topCareer}`);
    let safeScore = data.score;
    if (safeScore === undefined || safeScore === null || isNaN(Number(safeScore)) || safeScore === 'NaN' || safeScore === 'undefined') safeScore = 3.0;
    const unifiedRec = data.recommendation || {};
    const expMl = data.experimental_ml || unifiedRec.experimental_ml || {};
    const reasons = Array.isArray(unifiedRec.reasoning) ? unifiedRec.reasoning : [];
    const reasonHtml = reasons.length
      ? `<ul style="margin-top:8px;">${reasons.slice(0, 4).map(r => `<li>${cwEscapeHtml(r)}</li>`).join('')}</ul>`
      : '';
    const expHtml = (expMl && expMl.available)
      ? `<div class="experimental-ml-card" style="margin-top:16px;padding:12px;border:1px dashed #888;border-radius:8px;background:#f8fafc;">
           <p><b>Experimental ML Preview (Synthetic-Trained, Exploratory Only):</b> ${safeText(expMl.predicted_career, 'Abstained (Ambiguous Input)')}</p>
           <p style="font-size:0.9em;color:#555;">${safeText(expMl.disclaimer, '')}</p>
         </div>`
      : '';
    resultBox.innerHTML = `
        <h2>${safeCategory} Career Recommendations</h2>
        <div class="results-summary">
          <p><b>Selected Category:</b> ${safeCategory}</p>
          <p><b>Top Recommended Career:</b> ${cwEscapeHtml(topCareer)}</p>
          <p><b>Your Strength:</b> ${safeStrength}</p>
          <p><b>Score:</b> ${Number(safeScore).toFixed(2)} / 5.00</p>
          ${reasonHtml}
          <p style="font-size:0.85em;color:#555;margin-top:8px;">${safeText(unifiedRec.disclaimer, 'Recommendations are exploratory career guidance, not definitive career assignments.')}</p>
        </div>
        ${expHtml}
        <h2 style="margin-top:24px;">Your Personalized Career Roadmap</h2>
        ${renderCareerCards(safeCareers, careerSkills, careerExams, careerColleges, careerInternships)}
      `;

    }

// ── Scout Chat (only on Scout page — #userInput exists) ──────────────────────
(function () {
const chatBox = document.querySelector('.chat-box');
const userInput = document.getElementById('userInput');
const _scoutSendBtn = document.getElementById('sendBtn');

// Only initialise Scout chat when the Scout-specific input exists
if (!userInput) return;

if (_scoutSendBtn) {
    _scoutSendBtn.addEventListener('click', scoutSendMessage);
    userInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            scoutSendMessage();
        }
    });
}

let _scoutInFlight = false;

if (chatBox && !chatBox.children.length) {
    const emptyHint = document.createElement('div');
    emptyHint.className = 'cw-empty';
    emptyHint.id = 'scoutEmptyState';
    emptyHint.textContent = 'Ask Scout AI about career paths, required skills, exams, or study plans.';
    chatBox.appendChild(emptyHint);
}

async function scoutSendMessage() {
    if (_scoutInFlight) return;
    const message = userInput.value.trim();
    if (!message) return;
    const emptyEl = document.getElementById('scoutEmptyState');
    if (emptyEl) emptyEl.remove();

    _scoutInFlight = true;
    cwSetLoading(sendBtn, true, 'Sending...');
    addMessage(message, 'user');
    userInput.value = '';
    showThinkingBubble();

    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), 25000) : null;

    try {
        const _scoutHdrs = { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' };
        const _scoutCsrf = await cwGetCsrfToken();
        if (_scoutCsrf) _scoutHdrs['X-CSRF-Token'] = _scoutCsrf;

        const response = await fetch('/api/scout?stream=1', {
            method: 'POST',
            credentials: 'include',
            headers: _scoutHdrs,
            signal: controller ? controller.signal : undefined,
            body: JSON.stringify({ message })
        });
        removeThinkingBubble();
        if (handleAuthError(response)) return;
        if (!response.ok) {
            const errData = await response.json().catch(() => ({ message: 'Request failed' }));
            const errMsg = cwExtractErrorMessage(errData, 'Request failed');
            addMessage(`Error: ${errMsg}`, 'ai');
            return;
        }

        const contentType = response.headers.get('content-type') || '';
        if (contentType.includes('text/event-stream') && response.body) {
            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            const aiBubble = addMessage('', 'ai');
            let fullText = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                const chunkStr = decoder.decode(value, { stream: true });
                const lines = chunkStr.split('\n');
                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        try {
                            const payload = JSON.parse(line.slice(6));
                            if (payload.chunk) {
                                fullText += payload.chunk;
                                if (aiBubble) aiBubble.innerHTML = renderMarkdown(fullText);
                            }
                        } catch (e) {}
                    }
                }
            }
        } else {
            const data = await response.json();
            if (data.reply) {
                addMessage(data.reply, 'ai');
            } else {
                addMessage(`Error: ${cwExtractErrorMessage(data, 'Unknown error occurred.')}`, 'ai');
            }
        }
    } catch (error) {
        removeThinkingBubble();
        const msg = (error && error.name === 'AbortError')
            ? 'Request timed out. Please try again.'
            : 'Unable to reach Scout right now. Please try again.';
        addMessage(`Error: ${msg}`, 'ai');
    } finally {
        if (timer) clearTimeout(timer);
        _scoutInFlight = false;
        cwSetLoading(sendBtn, false);
    }
}

function renderMarkdown(text) {
    // Escape raw HTML to prevent XSS
    const escape = s => s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

    const lines = text.split('\n');
    let html = '';
    let inUl = false, inOl = false;

    const closeLists = () => {
        if (inUl) { html += '</ul>'; inUl = false; }
        if (inOl) { html += '</ol>'; inOl = false; }
    };

    const inlineFormat = raw => {
        // Bold: **text** or __text__
        let s = escape(raw);
        s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
        s = s.replace(/__(.+?)__/g, '<strong>$1</strong>');
        // Italic: *text* or _text_
        s = s.replace(/\*([^*]+?)\*/g, '<em>$1</em>');
        s = s.replace(/_([^_]+?)_/g, '<em>$1</em>');
        // Inline code
        s = s.replace(/`([^`]+?)`/g, '<code>$1</code>');
        return s;
    };

    for (let i = 0; i < lines.length; i++) {
        const raw = lines[i];
        const trimmed = raw.trim();
        if (!trimmed) { closeLists(); html += '<br>'; continue; }

        // Unordered list: lines starting with - • * (not **)
        const ulMatch = trimmed.match(/^(?:[-•*])\s+(.+)/);
        // Ordered list: lines starting with 1. 2. etc.
        const olMatch = trimmed.match(/^(\d+)\.\s+(.+)/);

        if (ulMatch) {
            if (inOl) { html += '</ol>'; inOl = false; }
            if (!inUl) { html += '<ul>'; inUl = true; }
            html += `<li>${inlineFormat(ulMatch[1])}</li>`;
        } else if (olMatch) {
            if (inUl) { html += '</ul>'; inUl = false; }
            if (!inOl) { html += '<ol>'; inOl = true; }
            html += `<li>${inlineFormat(olMatch[2])}</li>`;
        } else {
            closeLists();
            html += `<p>${inlineFormat(trimmed)}</p>`;
        }
    }
    closeLists();
    // Remove leading/trailing lone <br>
    return html.replace(/^(<br>)+|(<br>)+$/g, '');
}

function addMessage(text, sender) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'chat-bubble ' + sender;
    if (sender === 'ai') {
        msgDiv.innerHTML = renderMarkdown(text);
    } else {
        msgDiv.textContent = text;
    }
    chatBox.appendChild(msgDiv);
    chatBox.scrollTop = chatBox.scrollHeight;
}

let thinkingDiv = null;
let thinkingInterval = null;
function showThinkingBubble() {
    thinkingDiv = document.createElement('div');
    thinkingDiv.className = 'chat-bubble thinking';
    thinkingDiv.textContent = '.';
    chatBox.appendChild(thinkingDiv);
    chatBox.scrollTop = chatBox.scrollHeight;
    let dots = 1;
    thinkingInterval = setInterval(() => {
        if (dots < 3) {
            thinkingDiv.textContent += '.';
            dots++;
        } else {
            thinkingDiv.textContent = '.';
            dots = 1;
        }
    }, 500);
}
function removeThinkingBubble() {
    if (thinkingInterval) clearInterval(thinkingInterval);
    if (thinkingDiv) thinkingDiv.remove();
    thinkingDiv = null;
    thinkingInterval = null;
}
})(); // end Scout Chat IIFE
// ─────────────────────────────────────────────────────────────────────────────

// CWI Score Calculator logic for dropdown and autofill
const careerOptions = [
  "Teacher", "Accountant", "Graphic Designer", "Biotechnologist", "Marketing Manager", "Civil Engineer", "Investment Banker", "Software Engineer", "Nurse", "Data Scientist", "Cybersecurity Analyst", "Doctor", "Financial Analyst", "Mechanical Engineer", "AI Engineer", "UX Designer"
];

async function fetchCareerData(career) {
    try {
        const res = await fetch(`/api/career-data?career=${encodeURIComponent(career)}`);
        if (!res.ok) throw new Error("Career data not found");
        return await res.json();
    } catch (e) {
        // fallback: blank values
        return {
            interest: "",
            skill: "",
            academics: "",
            personality: "",
            demand: ""
        };
    }
}

window.onload = function() {
  const form = document.getElementById('cwiForm');
  if (!form) return;
  const careerSelect = document.createElement('select');
  careerSelect.id = 'cwiCareerSelect';
  careerSelect.name = 'career';
  careerSelect.className = 'input';
  careerSelect.setAttribute('aria-label', 'Career Name');
  careerOptions.forEach(c => {
    const opt = document.createElement('option');
    opt.value = c;
    opt.textContent = c;
    careerSelect.appendChild(opt);
  });
  const careerLabel = form.querySelector('#careerLabel') || form.querySelector('label');
  const oldInput = careerLabel ? careerLabel.querySelector('input[name="career"]') : null;
  if (oldInput) {
    careerLabel.setAttribute('for', 'cwiCareerSelect');
    oldInput.replaceWith(careerSelect);
  } else if (careerLabel) {
    careerLabel.replaceWith(careerSelect);
  }

    // Do not hide autofilled inputs; keep them visible for form validation

    careerSelect.onchange = async function() {
        const data = await fetchCareerData(careerSelect.value);
        form.interest.value = Math.round(Number(data.interest) || 0);
        form.skill.value = Math.round(Number(data.skill) || 0);
        form.academics.value = Math.round(Number(data.academics) || 0);
        form.personality.value = Math.round(Number(data.personality) || 0);
        form.demand.value = Math.round(Number(data.demand) || 0);
    };

  // Trigger autofill for first career
  careerSelect.onchange();
};

// AUTH LOGIC
// Login and signup forms are handled by login.html and signup.html using httpOnly session cookies.

// Profile
const profileDetails = document.getElementById('profileDetails');
if (profileDetails) {
  fetch('/api/auth/profile', {
    method: 'GET',
    credentials: 'include'
  })
  .then(function(res) { if (handleAuthError(res)) throw new Error('auth'); return res.json(); })
  .then(data => {
    if (data.email) {
      profileDetails.innerHTML = `<b>Email:</b> ${cwEscapeHtml(data.email)}`;
    } else {
      profileDetails.textContent = 'Profile not found.';
    }
  });
}

// Logout
const logoutBtn = document.getElementById('logoutBtn');
if (logoutBtn) {
  logoutBtn.onclick = async function() {
    localStorage.removeItem('userEmail');
    const csrf = await cwGetCsrfToken();
    fetch('/api/auth/logout', {
      method: 'POST',
      credentials: 'include',
      headers: csrf ? { 'X-CSRF-Token': csrf } : {}
    }).finally(function() {
      window.location.href = 'login.html';
    });
  };
}

// Async PDF report download handler (Enqueue -> Poll -> Download)
async function downloadPdfAsync(payload) {
  try {
    const pdfHeaders = { 'Content-Type': 'application/json', 'X-Async-Task': '1' };
    const csrf = await cwGetCsrfToken();
    if (csrf) pdfHeaders['X-CSRF-Token'] = csrf;
    const response = await fetch('/download/pdf', {
      method: 'POST',
      credentials: 'include',
      headers: pdfHeaders,
      body: JSON.stringify(payload)
    });

    if (response.status === 202) {
      const data = await response.json();
      const taskId = data.task_id;
      for (let attempt = 0; attempt < 30; attempt++) {
        await new Promise(r => setTimeout(r, 1000));
        const stRes = await fetch(`/download/pdf/status/${taskId}`, { credentials: 'include' });
        if (handleAuthError(stRes)) return;
        if (stRes.ok) {
          const st = await stRes.json();
          if (st.status === 'done' && st.download_url) {
            window.location.href = st.download_url;
            return;
          } else if (st.status === 'failed') {
            throw new Error(st.error || 'PDF report generation failed');
          }
        } else {
          const errJson = await stRes.json().catch(() => ({}));
          throw new Error(cwExtractErrorMessage(errJson, 'Unable to check PDF task status.'));
        }
      }
      throw new Error('PDF generation timed out. Please try again.');
    } else if (response.ok) {
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'careerwave_report.pdf';
      document.body.appendChild(a);
      a.click();
      a.remove();
    } else {
      throw new Error('Failed to generate PDF');
    }
  } catch (err) {
    console.error('Async PDF download error:', err);
    alert('Error generating PDF report. Please try again.');
  }
}

