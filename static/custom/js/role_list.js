// role_list.js — renders the User Access "Roles" table (Console Access styling)
$(document).ready(function () {
    const roleBaseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildRoleUrl = (suffix = '') => `${roleBaseUrl}${suffix}`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');

    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2).map(w => w[0] || '').join('').toUpperCase();

    let table = $('#role_table').DataTable({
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
            url: buildRoleUrl('ajax/'),
            type: 'GET',
        },
        columns: [
            {
                data: 'name',
                responsivePriority: 1,
                name: 'name',
                render: function (data, type, row) {
                    return `
                    <div style="display:flex;align-items:center;">
                        <span class="role-chip">${esc(initials(data))}</span>
                        <div>
                            <a href="${buildRoleUrl(`${row.id}/`)}" class="role-name text-decoration-none">${esc(data)}</a>
                            <div class="role-code">${esc(row.code)}</div>
                        </div>
                    </div>`;
                }
            },
            { data: 'initial', name: 'initial', render: esc },
            { data: 'shortname', name: 'shortname', render: esc },
            {
                data: 'groups',
                name: 'groups',
                orderable: true,
                render: function (data, type, row) {
                    if (!data || !data.length) {
                        return '<span class="text-muted" style="font-size:0.75rem;">—</span>';
                    }
                    const chips = data.map(g => `<span class="hf-tag-chip">${esc(g)}</span>`).join('');
                    const extra = row.group_total > data.length ? `<span class="hf-tag-more">${hfT('+{n} more', { n: row.group_total - data.length })}</span>` : '';
                    return `<a href="${buildRoleUrl(`${row.id}/#groups`)}" class="hf-member-link hf-tag-list" title="${hfT('View groups')}">${chips}${extra}</a>`;
                }
            },
            {
                data: 'user_count',
                name: 'user_count',
                orderable: true,
                render: function (data, type, row) {
                    const n = data || 0;
                    return `<a href="${buildRoleUrl(`${row.id}/#users`)}" class="hf-member-link hf-users-link ${n ? '' : 'empty'}" title="${hfT('View assigned users')}"><i class="fas fa-user-friends"></i><span>${n === 1 ? hfT('1 User') : hfT('{n} Users', { n })}</span><i class="fas fa-chevron-right hf-users-link-caret"></i></a>`;
                }
            },
            {
                data: 'status',
                name: 'status',
                render: function (data) {
                    const isActive = data === 'Active';
                    return `<span class="status-pill"><span class="status-dot ${isActive ? 'active' : 'inactive'}"></span>${data ? hfT(data) : ''}</span>`;
                }
            },
            {
                data: null,
                responsivePriority: 1,
                orderable: false,
                searchable: false,
                className: 'hf-actions-cell',
                render: function (data, type, row) {
                    const deleteUrl = buildRoleUrl(`${row.id}/soft-delete/`);
                    const label = (row.name || row.code || '').replace(/'/g, "\\'");
                    return `
                    <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <a href="${buildRoleUrl(`${row.id}/edit/`)}" class="hf-action-btn edit" title="${hfT('Edit')}"><i class="far fa-edit"></i></a>
                    <button type="button" class="hf-action-btn delete" onclick="confirmDeleteRole(${row.id}, '${label}')" title="${hfT('Delete')}"><i class="far fa-trash-alt"></i></button>`;
                }
            }
        ],
        dom: 'rt<"hf-table-footer"ip>',
        language: {
            paginate: { first: hfT('First'), last: hfT('Last'), previous: hfT('Previous'), next: hfT('Next') },
            info: hfT('Showing _START_ to _END_ of _TOTAL_ roles'),
            infoFiltered: hfT('(filtered from _MAX_ total)'),
            zeroRecords: hfT('No matching roles'),
            infoEmpty: hfT('No roles found'),
        },
        pageLength: 10,
    });

    // Free-text search box
    let searchTimer = null;
    $('#role-search').on('keyup', function () {
        clearTimeout(searchTimer);
        const val = this.value;
        searchTimer = setTimeout(() => table.search(val).draw(), 250);
    });

    // Status quick filter (matches the "status" column, index 3)
    $('#role-status-toggle button').on('click', function () {
        $('#role-status-toggle button').removeClass('active');
        $(this).addClass('active');
        table.column(5).search($(this).data('value') || '', false, false).draw();
    });
});

function confirmDeleteRole(id, name) {
    Swal.fire({
        title: hfT('Delete role "{name}"?', { name }),
        text: hfT('This will perform a soft delete.'),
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
