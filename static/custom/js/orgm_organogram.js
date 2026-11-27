// orgm_organogram.js — Organization Management organogram (d3-org-chart v3).
// Same data as the original organogram (build_organogram_context), redrawn in place whenever an organization,
// position, employee or assignment changes (polls the structure version every 30s while the tab is visible).
// In-place edits call the original organogram's endpoints (quick add / rename / assign / relocate).
$(function () {  // after the DOM: main.html renders page scripts before the content block
    const root = document.getElementById('og2');
    if (!root || !window.d3 || !d3.OrgChart) return;
    const cfg = root.dataset;
    const $q = (sel) => root.querySelector(sel);
    const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const at = (pattern, id) => String(pattern).replace('/0/', `/${id}/`);
    const csrf = () => document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2).map(w => w[0] || '').join('').toUpperCase() || '?';
    const readJson = (id) => { const el = document.getElementById(id); return el ? JSON.parse(el.textContent) : null; };
    const palette = readJson('orgm-palette') || {};
    const orgStyle = (id) => (palette.company || []).includes(Number(id)) ? palette.style : `--org-h:${(Number(id || 0) * 47) % 360}`;
    const fmtDate = (iso) => (iso ? new Date(iso + 'T00:00:00').toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' }) : '');

    const params = new URLSearchParams(location.search);
    const state = {
        organization: params.get('organization') || '',
        as_of: params.get('as_of') || '',
        q: params.get('q') || '',            // server-side narrowing (deep links from employee / position pages)
        position: params.get('position') || '',
    };
    let version = cfg.version;
    let rows = [];
    let seatHistory = readJson('og2-history') || [];
    let chart = null;
    let openId = null;
    let busy = false;
    let lastSync = new Date();

    const historical = () => !!state.as_of && state.as_of < cfg.today;

    // ---------------------------------------------------------------- data -> chart rows
    const LOOSE_GROUP_FROM = 10;  // more single positions without a "Reports to" than this are tucked into one card
    const OPEN_DEPTH = 2;  // levels open on load

    // _meta rows are drawing aids (the company node, the loose-positions card), not positions.
    function flatten(bundle) {
        const out = [];
        let trees = (bundle && bundle.trees) || [];
        if (!trees.length) return out;
        let top = null;
        if (trees.length > 1) {  // one canvas: a small company node above the separate branches
            top = '__root__';
            const orgSel = $q('#og2-org');
            out.push({ id: top, parentId: null, _meta: 'root', _depth: 0, name: state.organization ? orgSel.options[orgSel.selectedIndex].text : hfT('All organizations') });
        }
        const loose = top ? trees.filter((t) => !(t.children || []).length) : [];
        let looseParent = top;
        if (loose.length > LOOSE_GROUP_FROM) {
            trees = trees.filter((t) => (t.children || []).length);
            looseParent = '__loose__';
            out.push({ id: looseParent, parentId: top, _meta: 'loose', _depth: 1, _count: loose.length, name: hfT('No reporting line') });
        }
        const walk = (node, parentId, depth) => {
            const kids = node.children || [];
            out.push(Object.assign({}, node, { parentId, children: undefined, _kids: kids.length, _depth: depth }));
            kids.forEach((child) => walk(child, node.id, depth + 1));
        };
        const base = top ? 1 : 0;
        trees.forEach((t) => walk(t, top, base));
        if (looseParent !== top) loose.forEach((t) => walk(t, looseParent, 2));
        if (top) out[0]._count = out.filter((r) => !r._meta).length;
        return out;
    }

    function personLine(n) {
        if (!n.incumbent_count) return hfT('Vacant');
        if (n.incumbent_count > 1) return hfT('{n} people', { n: n.incumbent_count });
        return n.incumbents[0].name || hfT('Unnamed');
    }

    function nodeHtml(d) {
        const n = d.data;
        if (n._meta) {
            return `<div class="og2-node og2-root ${n._meta === 'loose' ? 'og2-loose' : ''}" style="width:${d.width}px;height:${d.height}px">
                <span class="og2-root-icon"><i class="fas ${n._meta === 'loose' ? 'fa-unlink' : 'fa-building'}"></i></span>
                <div><b>${esc(n.name)}</b><span>${esc(hfT('{n} positions', { n: n._count }))}</span></div></div>`;
        }
        const vacant = !n.incumbent_count;
        const multi = n.incumbent_count > 1;
        const person = personLine(n);
        const avatar = vacant ? '<i class="fas fa-user-slash"></i>' : (multi ? '<i class="fas fa-user-friends"></i>' : esc(initials(person)));
        const title = !vacant && !multi ? (n.incumbents[0].title || '') : '';
        const badges = [
            n.is_new ? `<span class="og2-badge new">${esc(hfT('New'))}</span>` : '',
            n.is_probation ? `<span class="og2-badge probation">${esc(hfT('Probation'))}</span>` : '',
        ].join('');
        // Stripe colour = legend status; the organization's own colour is the dot in the footer
        const status = vacant ? '' : multi ? 'multi' : n.is_probation ? 'probation' : n.is_new ? 'new' : '';
        const cls = ['og2-node', vacant && 'is-vacant', multi && 'is-multi', n._highlighted && 'is-hit',
            n._upToTheRootHighlighted && 'is-path', String(openId) === String(n.id) && 'is-open'].filter(Boolean).join(' ');
        return `<div class="${cls}" style="${orgStyle(n.organization_id)};width:${d.width}px;height:${d.height}px">
            <div class="og2-node-strip ${status}"></div>
            <div class="og2-node-main">
                <span class="og2-node-avatar">${avatar}</span>
                <div class="og2-node-text">
                    <div class="og2-node-person" title="${esc(person)}">${esc(person)}</div>
                    <div class="og2-node-pos" title="${esc(n.name)}">${esc(n.name)}</div>
                    ${title ? `<div class="og2-node-title" title="${esc(title)}">${esc(title)}</div>` : ''}
                </div>
            </div>
            <div class="og2-node-foot">
                <span class="og2-node-org" title="${esc(n.organization_name || '')}">${n.organization_name ? '<i class="orgm-org-dot"></i>' : ''}<span>${esc(n.organization_name || '')}</span></span>
                ${badges}
            </div>
        </div>`;
    }

    function render(flat, keep) {
        const host = $q('#og2-canvas');
        $q('#og2-empty').hidden = flat.length > 0;
        host.hidden = !flat.length;
        if (!flat.length) return;
        if (keep && chart) {  // keep open branches across live refreshes
            const open = new Set(chart.getChartState().allNodes.filter((x) => x.children).map((x) => String(x.data.id)));
            flat.forEach((r) => { if (open.has(String(r.id))) r._expanded = true; });
        } else {  // first levels open; the loose-positions card stays closed until clicked
            flat.forEach((r) => { if (r._depth < OPEN_DEPTH + 1 && r._meta !== 'loose' && r.parentId !== '__loose__') r._expanded = true; });
        }
        const first = !chart;
        chart = chart || new d3.OrgChart();
        chart.container(host)
            .data(flat)
            .nodeId((d) => d.id)
            .parentNodeId((d) => d.parentId)
            .nodeWidth((d) => (d.data._meta ? 230 : 256))
            .nodeHeight((d) => (d.data._meta ? 64 : 112))
            .childrenMargin(() => 52)
            .siblingsMargin(() => 20)
            .neighbourMargin(() => 20)
            .compactMarginBetween(() => 20)
            .compactMarginPair(() => 40)
            .initialExpandLevel(1)  // which levels start open is set on the rows above
            .nodeUpdate(function () { d3.select(this).select('.node-rect').attr('stroke', 'none'); })  // drop the library's pink highlight; cards style it
            .linkUpdate(function (d) {
                d3.select(this).attr('stroke', d.data._upToTheRootHighlighted ? '#4A6CC4' : '#C5CAD3')
                    .attr('stroke-width', d.data._upToTheRootHighlighted ? 2.5 : 1.4);
            })
            .buttonContent(({ node }) => `<div class="og2-expander">${node.children ? '<i class="fas fa-minus"></i>' : '<i class="fas fa-plus"></i>'}<span>${node.data._kids || ''}</span></div>`)
            .nodeContent((d) => nodeHtml(d))
            .onNodeClick((d) => {
                const n = d && d.data ? d.data : d;
                if (n._meta !== 'loose') return openDrawer(String(n.id));
                chart.onButtonClick(null, d);  // the card opens/closes its list, like its +/- button
                return undefined;
            })
            .render();
        if (first) chart.fit();
    }

    function updateStats() {
        const positions = rows.filter((r) => !r._meta);
        const vacant = positions.filter((r) => !r.incumbent_count).length;
        $q('#og2-n-positions').textContent = positions.length;
        $q('#og2-n-filled').textContent = positions.length - vacant;
        $q('#og2-n-vacant').textContent = vacant;
    }

    function setDetached(n) {
        const el = $q('#og2-detached');
        el.hidden = !n;
        el.querySelector('span').textContent = hfT('{n} positions start their own branch', { n });
    }

    // ---------------------------------------------------------------- loading + live updates
    function query() {
        const p = new URLSearchParams();
        Object.entries(state).forEach(([k, v]) => { if (v) p.set(k, v); });
        return p;
    }

    async function refresh(reason) {
        if (busy) return;
        busy = true;
        $q('#og2-loading').hidden = reason === 'live';
        try {
            const res = await fetch(`${cfg.dataUrl}?${query()}`, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            version = data.version;
            seatHistory = data.history || [];
            rows = flatten(data.chart);
            render(rows, reason === 'live' || reason === 'action');
            updateStats();
            setDetached(data.detached);
            if (openId && rows.some((r) => String(r.id) === openId)) openDrawer(openId, true);
            else if (openId) closeDrawer();
            if (!$q('#og2-recent').hidden) renderRecent();
            if (reason === 'live') toast(hfT('Organogram updated with the latest changes.'));
            lastSync = new Date();
            setLive(true);
        } catch (e) {
            setLive(false);
        } finally {
            busy = false;
            $q('#og2-loading').hidden = true;
        }
    }

    async function poll() {
        if (document.hidden || busy) return;
        try {
            const res = await fetch(cfg.versionUrl, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
            const data = await res.json();
            if (data.version !== version) await refresh('live');
            else { lastSync = new Date(); setLive(true); }
        } catch (e) { setLive(false); }
    }

    function setLive(ok) {
        const el = $q('#og2-live');
        el.classList.toggle('is-off', !ok);
        $q('#og2-live-text').textContent = ok
            ? hfT('Live · checked {time}', { time: lastSync.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) })
            : hfT('Offline · retrying');
    }

    function syncUrl() {
        const p = query();
        window.history.replaceState(null, '', `${location.pathname}${p.toString() ? '?' + p : ''}`);
        $q('#og2-today').hidden = !historical();
        $q('#og2-historical').hidden = !historical();
    }

    let toastTimer = null;
    function toast(text) {
        const el = document.getElementById('og2-toast');
        el.querySelector('span').textContent = text;
        el.hidden = false;
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => { el.hidden = true; }, 3500);
    }

    // ---------------------------------------------------------------- find on chart
    const findInput = $q('#og2-find');
    const findBox = $q('#og2-find-results');
    function findMatches(text) {
        const t = text.trim().toLowerCase();
        if (t.length < 2) return [];
        return rows.filter((r) => !r._meta && (
            (r.name || '').toLowerCase().includes(t)
            || (r.incumbents || []).some((i) => (i.name || '').toLowerCase().includes(t) || (i.employee_code || '').toLowerCase().includes(t))
        )).slice(0, 8);
    }
    function focusNode(id) {
        chart.clearHighlighting();
        chart.setUpToTheRootHighlighted(id).render();  // opens the path down to it and highlights the line
        openDrawer(String(id));
        // Frame the card with its manager and reports in view (setCentered would zoom into the card alone).
        setTimeout(() => {
            const node = chart.getChartState().allNodes.find((x) => String(x.data.id) === String(id));
            if (node && chart.zoomTreeBounds) {
                chart.zoomTreeBounds({ x0: node.x - 650, x1: node.x + 1050, y0: node.y - 260, y1: node.y + 480, params: { animate: true, scale: true } });  // room on the right for the panel
            }
        }, 450);
    }
    findInput.addEventListener('input', () => {
        const hits = findMatches(findInput.value);
        findBox.hidden = !findInput.value.trim();
        findBox.innerHTML = hits.length
            ? hits.map((r) => `<button type="button" data-id="${esc(r.id)}"><span class="og2-find-avatar">${r.incumbent_count ? esc(initials(personLine(r))) : '<i class="fas fa-user-slash"></i>'}</span>
                <span><b>${esc(personLine(r))}</b><small>${esc(r.name)}${r.organization_name ? ' · ' + esc(r.organization_name) : ''}</small></span></button>`).join('')
            : `<p>${esc(hfT('Nothing on the chart matches.'))}</p>`;
    });
    findBox.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-id]');
        if (!btn) return;
        findBox.hidden = true;
        focusNode(btn.dataset.id);
    });
    findInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { const first = findBox.querySelector('button[data-id]'); if (first) first.click(); }
        if (e.key === 'Escape') { findBox.hidden = true; }
    });
    document.addEventListener('click', (e) => { if (!e.target.closest('.og2-find')) findBox.hidden = true; });

    // ---------------------------------------------------------------- side panel
    const drawer = $q('#og2-drawer');
    const body = $q('#og2-drawer-body');

    function holderHtml(h, n) {
        const editable = !historical();
        return `<li class="og2-holder">
            <span class="og2-holder-avatar">${esc(initials(h.name))}</span>
            <div class="og2-holder-main">
                ${h.employee_id ? `<a href="${at(cfg.employeeUrl, h.employee_id)}" class="og2-holder-name">${esc(h.name || hfT('Unnamed'))}</a>` : `<span class="og2-holder-name">${esc(h.name || hfT('Unnamed'))}</span>`}
                <small>${esc([h.employee_code, h.title].filter(Boolean).join(' · '))}</small>
                <small>${esc(hfT('Since {date}', { date: fmtDate(h.effective) || '…' }))}${h.terminated ? ' → ' + esc(fmtDate(h.terminated)) : ''}
                    ${h.is_new ? `<span class="og2-badge new">${esc(hfT('New'))}</span>` : ''}${h.is_probation ? `<span class="og2-badge probation">${esc(hfT('Probation'))}</span>` : ''}</small>
                ${editable ? `<div class="og2-holder-actions">
                    <button type="button" data-act="replace" data-assignment="${h.assignment_id}" data-effective="${esc(h.effective)}"><i class="fas fa-exchange-alt"></i> ${esc(hfT('Replace'))}</button>
                    <button type="button" data-act="relocate" data-assignment="${h.assignment_id}"><i class="fas fa-people-carry"></i> ${esc(hfT('Relocate'))}</button>
                    <button type="button" data-act="vacate" data-assignment="${h.assignment_id}" data-effective="${esc(h.effective)}"><i class="fas fa-user-slash"></i> ${esc(hfT('Mark vacant'))}</button>
                    <a href="${at(cfg.assignmentEditUrl, h.assignment_id)}?next=${encodeURIComponent(location.pathname + location.search)}"><i class="far fa-edit"></i> ${esc(hfT('Edit'))}</a>
                </div>` : ''}
            </div>
        </li>`;
    }

    function openDrawer(id, quiet) {
        const n = rows.find((r) => String(r.id) === String(id));
        if (!n || n._meta) return;
        openId = String(id);
        const editable = !historical();
        const reports = rows.filter((r) => String(r.parentId) === String(n.id));
        const parent = rows.find((r) => String(r.id) === String(n.parentId) && !r._meta);
        const seat = seatHistory.filter((h) => String(h.position_id) === String(n.id)).slice(0, 8);
        body.innerHTML = `
            <div class="og2-d-head" style="${orgStyle(n.organization_id)}">
                <span class="og2-d-org"><span class="orgm-org-dot"></span>${esc(n.organization_name || hfT('No organization'))}</span>
                <h3 id="og2-d-title">${esc(n.name)}</h3>
                ${editable ? `<button type="button" class="og2-link-btn" data-act="rename"><i class="fas fa-pen"></i> ${esc(hfT('Rename'))}</button>` : ''}
                <a href="${at(cfg.positionUrl, n.id)}" class="og2-link-btn"><i class="far fa-id-badge"></i> ${esc(hfT('Open position page'))}</a>
            </div>
            <div class="og2-d-form" id="og2-d-form" hidden></div>
            <section class="og2-d-sec">
                <h4>${esc(n.incumbent_count > 1 ? hfT('Holders') : hfT('Holder'))}</h4>
                ${n.incumbent_count ? `<ul class="og2-holders">${n.incumbents.map((h) => holderHtml(h, n)).join('')}</ul>`
                    : `<div class="og2-vacant-box"><i class="fas fa-user-slash"></i><div><b>${esc(hfT('This position is vacant'))}</b>
                        ${editable ? `<button type="button" class="hf-btn-primary og2-sm" data-act="assign"><i class="fas fa-user-plus"></i> ${esc(hfT('Assign employee'))}</button>` : ''}</div></div>`}
            </section>
            <section class="og2-d-sec">
                <h4>${esc(hfT('Reporting line'))}</h4>
                <p class="og2-d-line"><i class="fas fa-level-up-alt"></i> ${parent ? `<button type="button" class="og2-jump" data-jump="${esc(parent.id)}">${esc(parent.name)}</button> <small>${esc(personLine(parent))}</small>` : esc(hfT('Top of this view'))}</p>
                <p class="og2-d-line"><i class="fas fa-level-down-alt"></i> ${reports.length
                    ? reports.slice(0, 6).map((r) => `<button type="button" class="og2-jump" data-jump="${esc(r.id)}">${esc(r.name)}</button>`).join(' ') + (reports.length > 6 ? ` <small>+${reports.length - 6}</small>` : '')
                    : esc(hfT('No direct reports'))}</p>
                ${editable ? `<button type="button" class="hf-btn-secondary og2-sm" data-act="add-under"><i class="fas fa-plus"></i> ${esc(hfT('Add position under'))}</button>` : ''}
            </section>
            <section class="og2-d-sec">
                <h4>${esc(hfT('History of this seat'))}</h4>
                ${seat.length ? `<ol class="og2-mini-tl">${seat.map((h) => `<li class="${h.is_current ? 'is-current' : ''}"><b>${esc(h.employee_display)}</b>
                    <small>${esc(fmtDate(h.effective) || '…')} → ${esc(h.terminated ? fmtDate(h.terminated) : hfT('Present'))}${h.title ? ' · ' + esc(h.title) : ''}</small></li>`).join('')}</ol>`
                    : `<p class="og2-muted">${esc(hfT('No assignments recorded yet.'))}</p>`}
            </section>`;
        drawer.hidden = false;
        $q('#og2-recent').hidden = true;
        if (!quiet && chart) chart.render();  // re-draw so the open card is outlined
    }

    function closeDrawer() {
        drawer.hidden = true;
        openId = null;
        if (chart) chart.render();
    }

    // Inline forms in the panel: each action posts to the original organogram endpoint, then the chart refreshes.
    function actionForm(act, data) {
        const n = rows.find((r) => String(r.id) === openId);
        const today = cfg.today;
        const forms = {
            rename: { title: hfT('Rename position'), url: at(cfg.quickRenameUrl, n.id),
                fields: `<label>${esc(hfT('Name'))}<input class="uf-input" name="name" required value="${esc(n.name)}"></label>` },
            'add-under': { title: hfT('Add position under {name}', { name: n.name }), url: cfg.quickAddUrl,
                fields: `<label>${esc(hfT('Name'))}<input class="uf-input" name="name" required></label>
                    <label>${esc(hfT('Code'))}<input class="uf-input" name="code" required maxlength="15"></label>
                    <input type="hidden" name="parent" value="${esc(n.id)}"><input type="hidden" name="organization" value="${esc(n.organization_id || '')}">
                    <a class="og2-link-btn" href="${cfg.positionAddUrl}?parent=${esc(n.id)}&organization=${esc(n.organization_id || '')}&next=${encodeURIComponent(location.pathname + location.search)}">${esc(hfT('Open the full form instead'))}</a>` },
            assign: { title: hfT('Assign employee'), url: at(cfg.quickAssignPositionUrl, n.id),
                fields: `<label>${esc(hfT('Employee'))}<select name="employee" data-search="employee" required></select></label>
                    <label>${esc(hfT('Start date'))}<input class="uf-input" type="date" name="effective" value="${today}" required></label>` },
            replace: { title: hfT('Replace holder'), url: at(cfg.quickAssignUrl, data.assignment),
                note: hfT('The current holder’s assignment ends the day before the new start date.'),
                fields: `<label>${esc(hfT('New holder'))}<select name="employee" data-search="employee" required></select></label>
                    <label>${esc(hfT('Start date'))}<input class="uf-input" type="date" name="effective" value="${today}" required></label>` },
            vacate: { title: hfT('Mark as vacant'), url: at(cfg.quickAssignUrl, data.assignment),
                note: hfT('The holder’s assignment ends on this date; the position stays on the chart as vacant.'),
                fields: `<input type="hidden" name="effective" value="${esc(data.effective || '')}">
                    <label>${esc(hfT('Last day'))}<input class="uf-input" type="date" name="terminated" value="${today}" required></label>
                    <label>${esc(hfT('Leaving the company?'))}<select name="termination_reason"><option value="">${esc(hfT('No, still employed'))}</option>
                        ${(readJson('og2-termination') || []).map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select></label>` },
            relocate: { title: hfT('Relocate holder'), url: at(cfg.quickRelocateUrl, data.assignment),
                note: hfT('Moves this person to a vacant position; this seat becomes vacant.'),
                fields: `<label>${esc(hfT('Move to (vacant position)'))}<select name="target_position_id" data-search="vacant" required></select></label>
                    <label>${esc(hfT('Start date at new position'))}<input class="uf-input" type="date" name="effective" value="${today}" required></label>` },
        };
        const f = forms[act];
        const box = $q('#og2-d-form');
        box.innerHTML = `<form class="og2-form" novalidate>
            <h4>${esc(f.title)}</h4>${f.note ? `<p class="og2-muted">${esc(f.note)}</p>` : ''}
            ${f.fields}
            <p class="og2-form-error" hidden></p>
            <div class="og2-form-actions"><button type="button" class="uf-link-btn" data-act="cancel-form">${esc(hfT('Cancel'))}</button>
                <button type="submit" class="hf-btn-primary og2-sm"><i class="fas fa-check"></i> ${esc(hfT('Save'))}</button></div>
        </form>`;
        box.hidden = false;
        box.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        $(box).find('select[data-search]').each(function () {
            const url = this.dataset.search === 'vacant' ? cfg.vacantSearchUrl : cfg.employeeSearchUrl;
            $(this).select2({
                dropdownParent: $(box), width: '100%',
                placeholder: this.dataset.search === 'vacant' ? hfT('Search vacant position...') : hfT('Search employee...'),
                ajax: { url, dataType: 'json', delay: 250, data: (p) => ({ q: p.term, page: p.page, exclude_position: n.id }),
                    processResults: (d) => ({ results: d.results || [], pagination: d.pagination }) },
            });
        });
        if (window.hfSelect) window.hfSelect(box);  // plain selects in the inline form (e.g. leaving reason)
        const form = box.querySelector('form');
        const first = form.querySelector('input:not([type=hidden])');
        if (first) first.focus();
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const err = form.querySelector('.og2-form-error');
            const missing = [...form.querySelectorAll('[required]')].some((el) => !String(el.value || '').trim());
            if (missing) { err.textContent = hfT('Please fill in every field.'); err.hidden = false; return; }
            const btn = form.querySelector('button[type=submit]');
            btn.disabled = true;
            try {
                const res = await fetch(f.url, { method: 'POST', body: new FormData(form), headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' } });
                const data = await res.json().catch(() => ({}));
                if (!res.ok || data.ok === false) {
                    err.textContent = data.error || (data.errors ? Object.values(data.errors).join(' ') : hfT('Could not save. Please try again.'));
                    err.hidden = false;
                    return;
                }
                box.hidden = true;
                toast(hfT('Saved. The organogram is up to date.'));
                await refresh('action');
            } finally { btn.disabled = false; }
        });
    }

    drawer.addEventListener('click', (e) => {
        const jump = e.target.closest('[data-jump]');
        if (jump) { focusNode(jump.dataset.jump); return; }
        const act = e.target.closest('[data-act]');
        if (!act) return;
        if (act.dataset.act === 'cancel-form') { $q('#og2-d-form').hidden = true; return; }
        actionForm(act.dataset.act, act.dataset);
    });

    // ---------------------------------------------------------------- recent changes
    function renderRecent() {
        const t = $q('#og2-recent-q').value.trim().toLowerCase();
        const changes = [];
        seatHistory.forEach((h) => {
            changes.push({ date: h.effective, kind: 'start', h });
            if (h.terminated) changes.push({ date: h.terminated, kind: 'end', h });
        });
        const list = changes
            .filter((c) => c.date && c.date <= (state.as_of || cfg.today))
            .filter((c) => !t || `${c.h.employee_display} ${c.h.position_name} ${c.h.organization_name}`.toLowerCase().includes(t))
            .sort((a, b) => (a.date < b.date ? 1 : -1))
            .slice(0, 60);
        $q('#og2-recent-list').innerHTML = list.length ? list.map((c) => `<li class="kind-${c.kind}">
            <span class="og2-rc-date">${esc(fmtDate(c.date))}</span>
            <b>${esc(c.h.employee_display)}</b>
            <span>${esc(c.kind === 'start' ? hfT('started as') : hfT('left'))} <button type="button" class="og2-jump" data-jump="${esc(c.h.position_id)}">${esc(c.h.position_name)}</button></span>
            <small>${esc(c.h.organization_name)}</small></li>`).join('') : `<p class="og2-muted">${esc(hfT('No changes found.'))}</p>`;
    }
    $q('#og2-recent').addEventListener('click', (e) => {
        const jump = e.target.closest('[data-jump]');
        if (jump && rows.some((r) => String(r.id) === jump.dataset.jump)) focusNode(jump.dataset.jump);
    });
    $q('#og2-recent-q').addEventListener('input', renderRecent);

    // ---------------------------------------------------------------- toolbar
    root.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-og2]');
        if (!btn) return;
        const act = btn.dataset.og2;
        if (act === 'close') closeDrawer();
        else if (act === 'close-recent') $q('#og2-recent').hidden = true;
        else if (act === 'recent') { const r = $q('#og2-recent'); r.hidden = !r.hidden; if (!r.hidden) { drawer.hidden = true; renderRecent(); } }
        else if (!chart) return;
        else if (act === 'zoom-in') chart.zoomIn();
        else if (act === 'zoom-out') chart.zoomOut();
        else if (act === 'fit') chart.fit();
        else if (act === 'expand') { chart.expandAll(); setTimeout(() => chart.fit(), 450); }
        else if (act === 'collapse') { chart.collapseAll(); setTimeout(() => chart.fit(), 450); }
        else if (act === 'export') chart.exportImg({ full: true, scale: 2, save: true });
        else if (act === 'fullscreen') {
            if (document.fullscreenElement) document.exitFullscreen();
            else if (root.requestFullscreen) root.requestFullscreen().then(() => setTimeout(() => chart.fit(), 300));
        }
    });
    $('#og2-org').on('change', function () { state.organization = this.value; state.q = state.position = ''; syncUrl(); closeDrawer(); chart = resetChart(); refresh('filter'); });
    $q('#og2-asof').addEventListener('change', function () { state.as_of = this.value && this.value < cfg.today ? this.value : ''; syncUrl(); refresh('filter'); });
    $q('#og2-today').addEventListener('click', () => { state.as_of = ''; $q('#og2-asof').value = ''; syncUrl(); refresh('filter'); });
    document.addEventListener('fullscreenchange', () => root.classList.toggle('is-fullscreen', !!document.fullscreenElement));

    function resetChart() {
        $q('#og2-canvas').innerHTML = '';
        return null;  // a new chart instance fits the new tree on first render
    }

    // ---------------------------------------------------------------- start
    rows = flatten(readJson('og2-chart'));
    render(rows, false);
    updateStats();
    setDetached(Number(cfg.detached) || 0);
    syncUrl();
    setLive(true);
    const deepLink = state.q || state.position;
    if (deepLink) {
        const hit = findMatches(deepLink)[0];
        if (hit) setTimeout(() => focusNode(hit.id), 400);
    }
    setInterval(poll, Math.max(10, Number(cfg.pollSeconds) || 30) * 1000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
});
