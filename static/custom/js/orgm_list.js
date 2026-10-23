// orgm_list.js — Organization Management lists (Organization / Position / Employee / Assignment).
// One DataTable per page; the table's data-* attributes carry the URLs, COLUMNS holds each entity's renderers.
$(document).ready(function () {
    const $table = $('#orgm_table');
    if (!$table.length) return;
    const entity = $table.data('orgmList');
    const urls = $table.data();
    const csrf = () => document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const at = (pattern, id) => String(pattern).replace('/0/', `/${id}/`);  // {% url ... 0 %} placeholders
    const dash = '<span class="orgm-muted">—</span>';
    const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2).map(w => w[0] || '').join('').toUpperCase() || '?';
    const palette = JSON.parse(document.getElementById('orgm-palette')?.textContent || '{}');
    // Company in its brand colour, other organizations a stable hue
    const orgStyle = (id) => (palette.company || []).includes(Number(id)) ? palette.style : `--org-h:${(Number(id || 0) * 47) % 360}`;
    const orgDot = (org) => org ? `<span class="orgm-org-dot" style="${orgStyle(org.id)}"></span>` : '';

    const statusCell = (data) => {
        const on = data === 'Active';
        return `<span class="orgm-status ${on ? 'on' : ''}">${esc(hfT(data || ''))}</span>`;
    };
    const nameCell = (title, sub, href, avatar) => `
        <div class="orgm-cell-main">
            ${avatar || ''}
            <div class="orgm-min0">
                <a href="${href}" class="orgm-link-strong">${esc(title)}</a>
                ${sub ? `<div class="orgm-sub">${sub}</div>` : ''}
            </div>
        </div>`;
    const people = (holders) => {
        if (!holders || !holders.length) return `<span class="orgm-pill vacant"><i class="fas fa-user-slash"></i> ${esc(hfT('Vacant'))}</span>`;
        const shown = holders.slice(0, 2).map(h => `<a href="${at(urls.linkEmployee, h.employee_id)}" class="orgm-person-chip" title="${esc(h.title || '')}">
            <span class="orgm-avatar xs">${esc(initials(h.name))}</span>${esc(h.name || hfT('Unnamed'))}</a>`).join('');
        const more = holders.length > 2 ? `<span class="hf-more-btn">${esc(hfT('+{n} more', { n: holders.length - 2 }))}</span>` : '';
        return `<div class="orgm-chips">${shown}${more}</div>`;
    };

    const COLUMNS = {
        organization: [
            { data: 'name', render: (d, t, r) => nameCell(d, `<span class="orgm-code">${esc(r.code)}</span>${r.shortname ? ` · ${esc(r.shortname)}` : ''}`,
                at(urls.detail, r.id), `<span class="orgm-avatar org" style="${orgStyle(r.id)}">${esc(initials(r.shortname || r.name))}</span>`) },
            { data: 'type', render: (d) => d ? `<span class="orgm-tag">${esc(d)}</span>` : dash },
            { data: 'parent', render: (d) => d ? `<a href="${at(urls.detail, d.id)}" class="orgm-link">${orgDot(d)}${esc(d.name)}</a>` : `<span class="orgm-pill top">${esc(hfT('Top level'))}</span>` },
            { data: 'position_count', className: 'orgm-num', render: (d, t, r) => `<a href="${urls.linkPositionList}?organization=${r.id}" class="orgm-count" title="${esc(hfT('View positions'))}">${d}</a>` },
            { data: 'headcount', className: 'orgm-num', render: (d, t, r) => `<a href="${urls.linkEmployeeList}?organization=${r.id}" class="orgm-count people" title="${esc(hfT('View people'))}"><i class="fas fa-user"></i> ${d}</a>` },
            { data: 'status', render: statusCell },
        ],
        position: [
            { data: 'name', render: (d, t, r) => nameCell(d, `<span class="orgm-code">${esc(r.code)}</span>${r.title ? ` · ${esc(r.title)}` : ''}`, at(urls.detail, r.id)) },
            { data: 'organization', render: (d) => d ? `<a href="${at(urls.linkOrganization, d.id)}" class="orgm-link">${orgDot(d)}${esc(d.name)}</a>` : dash },
            { data: 'parent', render: (d) => d ? `<a href="${at(urls.detail, d.id)}" class="orgm-link"><i class="fas fa-level-up-alt orgm-ico"></i> ${esc(d.name)}</a>` : `<span class="orgm-pill top">${esc(hfT('Top of the chart'))}</span>` },
            { data: 'level', className: 'orgm-num', render: (d) => d == null ? dash : `<span class="orgm-level">L${esc(d)}</span>` },
            { data: 'holders', render: people },
            { data: 'status', render: statusCell },
        ],
        employee: [
            { data: 'name', render: (d, t, r) => nameCell(d || hfT('Unnamed'),
                `<span class="orgm-code">${esc(r.code)}</span>${r.email ? ` · ${esc(r.email)}` : ''}${r.probation ? ` <span class="orgm-pill probation">${esc(hfT('Probation'))}</span>` : ''}`,
                at(urls.detail, r.id), `<span class="orgm-avatar">${esc(initials(d))}</span>`) },
            { data: 'level', render: (d) => d ? `<span class="orgm-tag">${esc(d)}</span>` : dash },
            { data: 'positions', orderable: false, render: (d) => d && d.length
                ? d.map(p => `<a href="${at(urls.linkPosition, p.id)}" class="orgm-seat"><b>${esc(p.name)}</b>${p.organization ? `<span>${esc(p.organization)}</span>` : ''}</a>`).join('')
                : `<span class="orgm-pill vacant">${esc(hfT('No position'))}</span>` },
            { data: 'hired', render: (d) => d ? `<span class="orgm-date">${esc(d)}</span>` : dash },
            { data: 'status', render: statusCell },
        ],
        assignment: [
            { data: 'employee', render: (d, t, r) => d.id
                ? nameCell(d.name || hfT('Unnamed'), `<span class="orgm-code">${esc(d.code)}</span>`, at(urls.detail, r.id), `<span class="orgm-avatar">${esc(initials(d.name))}</span>`)
                : nameCell(d.name || hfT('Vacant seat'), '', at(urls.detail, r.id), '<span class="orgm-avatar ghost"><i class="fas fa-user-slash"></i></span>') },
            { data: 'position', render: (d, t, r) => d ? `<a href="${at(urls.linkPosition, d.id)}" class="orgm-seat"><b>${esc(d.name)}</b><span>${esc([d.organization, r.title].filter(Boolean).join(' · '))}</span></a>` : dash },
            { data: 'movement', render: (d, t, r) => (d.value ? `<span class="orgm-move move-${esc(d.value)}">${esc(d.label)}</span>` : dash)
                + (r.termination ? ` <span class="orgm-move move-termination" title="${esc(hfT('Terminated'))}">${esc(r.termination)}</span>` : '') },
            { data: 'employment', render: (d) => d ? `<span class="orgm-tag">${esc(d)}</span>` : dash },
            { data: 'effective', render: (d, t, r) => `<span class="orgm-period">${esc(d || '…')} <i class="fas fa-long-arrow-alt-right"></i> ${esc(r.terminated || hfT('Present'))}</span>` },
            { data: 'state', orderable: false, render: (d) => `<span class="orgm-pill state-${esc(d)}">${esc(hfT(d.charAt(0).toUpperCase() + d.slice(1)))}</span>` },
            { data: 'status', render: statusCell },
        ],
    };

    const actions = {
        data: null, orderable: false, searchable: false, className: 'hf-actions-cell', responsivePriority: 1,
        render: (d, t, r) => {
            const label = esc(r.name || (r.employee && r.employee.name) || '');
            const on = r.status === 'Active';
            const back = encodeURIComponent(location.pathname);
            const extra = !on ? ''
                : entity === 'position' && !(r.holders || []).length
                    ? `<a href="${urls.linkAssign}?position=${r.id}" class="hf-action-btn assign" title="${esc(hfT('Assign someone'))}"><i class="fas fa-user-plus"></i></a>`
                    : entity === 'employee'
                        ? `<a href="${urls.linkAssign}?employee=${r.id}&next=${back}" class="hf-action-btn assign" title="${esc(hfT('Assign to a position'))}"><i class="fas fa-user-tag"></i></a>` : '';
            return `${extra}
                <a href="${at(urls.edit, r.id)}?next=${encodeURIComponent(location.pathname)}" class="hf-action-btn edit" title="${esc(hfT('Edit'))}"><i class="far fa-edit"></i></a>
                <button type="button" class="hf-action-btn ${on ? 'success' : 'muted'}" data-orgm-toggle="${r.id}" data-label="${label}" data-on="${on ? 1 : 0}" title="${esc(on ? hfT('Deactivate') : hfT('Activate'))}"><i class="fas ${on ? 'fa-toggle-on' : 'fa-toggle-off'}"></i></button>
                <button type="button" class="hf-action-btn delete" data-orgm-delete="${r.id}" data-label="${label}" title="${esc(hfT('Delete'))}"><i class="far fa-trash-alt"></i></button>`;
        },
    };

    const params = {};  // extra filters sent with every request (selects + chips + state)
    // A filter passed in the link (e.g. ?organization=5) starts applied
    const query = new URLSearchParams(location.search);
    $('.orgm-select[data-orgm-param]').each(function () {
        const value = query.get($(this).data('orgmParam'));
        if (value && $(this).find('option').filter((i, o) => o.value === value).length) {
            $(this).val(value).trigger('change.select2');
            params[$(this).data('orgmParam')] = value;
        }
    });
    // Extra filters go on every request (DataTables 2 drops ajax.data after the first one)
    $table.on('preXhr.dt', (e, settings, data) => { Object.assign(data, params); });
    const table = $table.DataTable({
        serverSide: true, processing: true, responsive: true, autoWidth: false, pageLength: 10,
        order: [[0, 'asc']],
        ajax: { url: urls.ajax },
        // Name, Status and Actions stay visible; other columns fold into the row's details first on narrow screens
        columns: COLUMNS[entity].map((c, i) => Object.assign({ name: c.data },
            i === 0 || c.data === 'status' ? { responsivePriority: 2 } : {}, c)).concat([actions]),
        dom: 'rt<"hf-table-footer"ip>',
        language: {
            paginate: { first: hfT('First'), last: hfT('Last'), previous: hfT('Previous'), next: hfT('Next') },
            info: hfT('Showing _START_ to _END_ of _TOTAL_ rows'),
            infoFiltered: hfT('(filtered from _MAX_ total)'),
            zeroRecords: hfT('Nothing matches these filters'),
            infoEmpty: hfT('No rows yet'),
            processing: `<span class="orgm-loading"><i class="fas fa-circle-notch fa-spin"></i> ${esc(hfT('Loading...'))}</span>`,
        },
    });

    let timer = null;
    $('#orgm-search').on('input', function () {
        clearTimeout(timer);
        const value = this.value;
        timer = setTimeout(() => table.search(value).draw(), 250);
    });
    $('#orgm-status-toggle').on('click', 'button', function () {
        $(this).addClass('active').siblings().removeClass('active');
        table.column($('#orgm-status-toggle').data('column')).search($(this).data('value') || '', false, false).draw();
    });
    $('.orgm-select[data-orgm-param]').on('change', function () {
        params[$(this).data('orgmParam')] = this.value;
        table.draw();
    });
    // Filter chips (and the KPI cards that mirror them) toggle together.
    $('[data-orgm-chip]').on('click', function () {
        const key = $(this).data('orgmChip');
        params[key] = params[key] === '1' ? '' : '1';
        $(`[data-orgm-chip="${key}"]`).toggleClass('active', params[key] === '1').attr('aria-pressed', params[key] === '1');
        table.draw();
    });
    const setState = (value) => {
        params.state = value;
        $('#orgm-state-toggle button').each(function () { $(this).toggleClass('active', ($(this).data('value') || '') === value); });
        table.draw();
    };
    $('#orgm-state-toggle').on('click', 'button', function () { setState($(this).data('value') || ''); });
    $('[data-orgm-state]').on('click', function () { setState(params.state === $(this).data('orgmState') ? '' : $(this).data('orgmState')); });

    const post = (url, extra) => {
        const $f = $('<form method="POST">').attr('action', url).appendTo('body');
        $f.append($('<input type="hidden" name="csrfmiddlewaretoken">').val(csrf()));
        Object.entries(extra || {}).forEach(([k, v]) => $f.append($('<input type="hidden">').attr('name', k).val(v)));
        $f.trigger('submit');
    };
    $table.on('click', '[data-orgm-toggle]', function () {
        const on = $(this).data('on') === 1;
        Swal.fire({
            title: on ? hfT('Deactivate "{name}"?', { name: $(this).data('label') }) : hfT('Activate "{name}"?', { name: $(this).data('label') }),
            text: on ? (entity === 'employee'
                ? hfT('Their current positions end today and their login is switched off. History is kept.')
                : hfT('It stays in history but is hidden from the organogram and pickers.'))
                : (entity === 'employee' ? hfT('Their login is switched back on. Assign them to a position again if needed.')
                    : hfT('It will show on the organogram and in pickers again.')),
            icon: 'question', showCancelButton: true, confirmButtonColor: '#4A6CC4', cancelButtonColor: '#aaa',
            confirmButtonText: on ? hfT('Deactivate') : hfT('Activate'), cancelButtonText: hfT('Cancel'),
        }).then((res) => { if (res.isConfirmed) post(at(urls.toggle, $(this).data('orgmToggle')), { next: location.pathname }); });
    });
    $table.on('click', '[data-orgm-delete]', function () {
        Swal.fire({
            title: hfT('Delete "{name}"?', { name: $(this).data('label') }),
            text: hfT('It is removed from lists and the organogram. An administrator can restore it.'),
            icon: 'warning', showCancelButton: true, confirmButtonColor: '#d33', cancelButtonColor: '#aaa',
            confirmButtonText: hfT('Yes, delete it!'), cancelButtonText: hfT('Cancel'),
        }).then((res) => { if (res.isConfirmed) post(at(urls.delete, $(this).data('orgmDelete'))); });
    });
});
