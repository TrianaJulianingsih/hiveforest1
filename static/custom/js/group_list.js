// group_list.js — renders the User Access "Groups" table (Console Access styling)
$(document).ready(function () {
    const groupBaseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildGroupUrl = (suffix = '') => `${groupBaseUrl}${suffix}`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');

    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2).map(w => w[0] || '').join('').toUpperCase();

    let statusFilter = '';
    let table = $('#group_table').DataTable({
        paging: true,
        searching: true,
        info: true,
        ordering: true,
        order: [[0, 'asc']],
        responsive: true,
        autoWidth: false,
        processing: true,
        serverSide: true,
        ajax: {
            url: buildGroupUrl('ajax/'),
            type: 'GET',
            data: function (d) { d.status_filter = statusFilter; },
        },
        columns: [
            {
                data: 'name',
                responsivePriority: 1,
                name: 'name',
                render: function (data, type, row) {
                    return `
                    <div class="flex items-start gap-3">
                        <div class="w-9 h-9 bg-[#EAECEE] border border-[#DFE1E4] rounded flex items-center justify-center text-xs font-bold">${esc(initials(data))}</div>
                        <div class="pt-1.5">
                            <a href="${buildGroupUrl(`${row.id}/`)}" class="text-sm font-semibold text-[#1D1F23] hover:text-[#4A6CC4] hover:underline">${esc(data)}</a>
                        </div>
                    </div>`;
                }
            },
            {
                data: 'department',
                name: 'department',
                orderable: false,
                render: function (data) {
                    return data
                        ? `<span class="px-2.5 py-0.5 border border-[#DFE1E4] rounded-full text-[13px] text-[#1D1F23]/80">${esc(data)}</span>`
                        : '<span class="text-[13px] text-[#7A7E84]">—</span>';
                }
            },
            {
                data: 'member_count',
                name: 'member_count',
                orderable: true,
                render: function (data, type, row) {
                    const detailUrl = buildGroupUrl(`${row.id}/#members`);
                    if (!data) {
                        return `<a href="${detailUrl}" class="text-[13px] font-medium text-[#7A7E84] hover:text-[#4A6CC4]">${hfT('0 Members')}</a>`;
                    }
                    const avatars = (row.member_initials || [])
                        .map(i => `<div class="w-7 h-7 bg-[#EAECEE] rounded-full flex items-center justify-center text-[11px] text-[#5F646C] font-semibold">${esc(i)}</div>`).join('');
                    const remaining = data - (row.member_initials || []).length;
                    const extra = remaining > 0
                        ? `<div class="w-7 h-7 bg-[#EAECEE] rounded-full flex items-center justify-center text-[10px] text-[#3A3C41] font-bold">+${remaining}</div>` : '';
                    return `
                    <a href="${detailUrl}" class="hf-member-link flex items-center gap-2" title="${hfT('View members')}">
                        <div class="avatar-stack">${avatars}${extra}</div>
                        <span class="text-[13px] font-medium">${data === 1 ? hfT('1 Member') : hfT('{n} Members', { n: data })}</span>
                        <i class="fas fa-chevron-right text-[10px] opacity-50"></i>
                    </a>`;
                }
            },
            {
                data: 'roles',
                name: 'roles',
                orderable: false,
                render: function (data, type, row) {
                    if (!data || !data.length) {
                        return '<span class="text-[13px] text-[#7A7E84]">—</span>';
                    }
                    const chips = data.map(r => `<span class="px-2 py-0.5 bg-[#F1F3F5] border border-[#DFE1E4] rounded text-[12px] text-[#3A3C41] font-medium">${esc(r)}</span>`).join('');
                    const extra = row.role_total > data.length ? `<span class="text-[12px] text-[#7A7E84] self-center">${hfT('+{n} roles', { n: row.role_total - data.length })}</span>` : '';
                    return `<a href="${buildGroupUrl(`${row.id}/#roles`)}" class="hf-member-link flex flex-wrap gap-1.5" title="${hfT('View linked roles')}">${chips}${extra}</a>`;
                }
            },
            {
                data: 'status',
                name: 'status',
                render: function (data) {
                    const isActive = data === 'Active';
                    return `<div class="flex items-center gap-2"><span class="w-1.5 h-1.5 rounded-full ${isActive ? 'bg-[#10B981]' : 'bg-[#7A7E84]'}"></span><span class="text-[13px] font-medium ${isActive ? '' : 'text-[#7A7E84]'}">${esc(hfT(data))}</span></div>`;
                }
            },
            {
                data: 'updated_at',
                name: 'updated_at',
                orderable: true,
                render: function (data, type, row) {
                    if (!data) {
                        return '<span class="text-[13px] text-[#7A7E84]">—</span>';
                    }
                    const by = row.updated_by ? `<div class="text-[12px] text-[#7A7E84]">by ${esc(row.updated_by)}</div>` : '';
                    return `<div class="text-[13px] font-medium text-[#1D1F23]/90">${esc(data)}</div>${by}`;
                }
            },
            {
                data: null,
                responsivePriority: 1,
                orderable: false,
                searchable: false,
                className: 'hf-actions-cell',
                render: function (data, type, row) {
                    const toggleUrl = buildGroupUrl(`${row.id}/toggle-active/`);
                    const deleteUrl = buildGroupUrl(`${row.id}/delete/`);
                    const editUrl = buildGroupUrl(`${row.id}/edit/`);
                    const isActive = row.status === 'Active';
                    const label = (row.name || '').replace(/'/g, "\\'");
                    return `
                    <form id="toggle-form-${row.id}" method="POST" action="${toggleUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <a href="${editUrl}" class="hf-action-btn edit" title="${hfT('Edit')}"><i class="far fa-edit"></i></a>
                    <button type="button" class="hf-action-btn ${isActive ? 'success' : 'muted'}" onclick="confirmToggleGroup(${row.id}, '${label}', ${isActive})" title="${isActive ? hfT('Deactivate') : hfT('Activate')}">
                        <i class="fas ${isActive ? 'fa-toggle-on' : 'fa-toggle-off'}"></i>
                    </button>
                    <button type="button" class="hf-action-btn delete" onclick="confirmDeleteGroup(${row.id}, '${label}')" title="${hfT('Delete')}"><i class="far fa-trash-alt"></i></button>`;
                }
            }
        ],
        dom: 'rt<"hf-table-footer"ip>',
        language: {
            paginate: { first: hfT('First'), last: hfT('Last'), previous: hfT('Previous'), next: hfT('Next') },
            info: hfT('Showing _START_ to _END_ of _TOTAL_ groups'),
            infoFiltered: hfT('(filtered from _MAX_ total)'),
            zeroRecords: hfT('No matching groups'),
            infoEmpty: hfT('No groups found'),
        },
        pageLength: 10,
    });

    let searchTimer = null;
    $('#group-search').on('keyup', function () {
        clearTimeout(searchTimer);
        const val = this.value;
        searchTimer = setTimeout(() => table.search(val).draw(), 250);
    });

    $('#group-status-toggle button').on('click', function () {
        $(this).addClass('active').siblings().removeClass('active');
        statusFilter = $(this).data('value');
        table.draw();
    });

});

function confirmToggleGroup(id, name, isActive) {
    Swal.fire({
        title: isActive ? hfT('Deactivate "{name}"?', { name }) : hfT('Activate "{name}"?', { name }),
        text: isActive
            ? hfT('Inactive groups are hidden from role/user assignment pickers going forward.')
            : hfT('The group becomes available again in assignment pickers.'),
        icon: 'warning',
        showCancelButton: true,
        confirmButtonColor: isActive ? '#d33' : '#2563EB',
        cancelButtonColor: '#aaa',
        confirmButtonText: isActive ? hfT('Yes, deactivate') : hfT('Yes, activate'),
        cancelButtonText: hfT('Cancel')
    }).then((result) => {
        if (result.isConfirmed) {
            document.getElementById(`toggle-form-${id}`).submit();
        }
    });
}

function confirmDeleteGroup(id, name) {
    Swal.fire({
        title: hfT('Delete group "{name}"?', { name }),
        text: hfT('This removes the group and its role/member links permanently. This cannot be undone.'),
        icon: 'warning',
        showCancelButton: true,
        confirmButtonColor: '#d33',
        cancelButtonColor: '#aaa',
        confirmButtonText: hfT('Yes, delete it!'),
        cancelButtonText: hfT('Cancel')
    }).then((result) => {
        if (result.isConfirmed) {
            document.getElementById(`delete-form-${id}`).submit();
        }
    });
}
