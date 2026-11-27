// user_list.js — renders the User Access "Users" table (Console Access styling)
$(document).ready(function () {
    const userBaseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildUserUrl = (suffix = '') => `${userBaseUrl}${suffix}`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');

    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2).map(w => w[0] || '').join('').toUpperCase();

    const renderTags = (items, total, kind, rowId) => {
        if (!items || !items.length) {
            return '<span class="text-xs text-[#7A7E84]">—</span>';
        }
        const chips = items.map(i => `<span class="px-2 py-0.5 bg-[#EAECEE] border border-[#DFE1E4] rounded text-[12px] text-[#3A3C41] font-medium">${esc(i)}</span>`).join('');
        const extra = total > items.length ? `<span class="hf-more-btn">${hfT('+{n} more', { n: total - items.length })}</span>` : '';
        const title = kind === 'groups' ? hfT('View all work groups') : hfT('View all roles');
        return `<a href="${buildUserUrl(`${rowId}/#${kind}`)}" class="hf-member-link flex flex-wrap gap-1.5" title="${title}">${chips}${extra}</a>`;
    };

    // Effective roles: direct ones as solid chips, inherited ones outlined with the group they come from.
    const renderRoles = (roles, total, rowId) => {
        if (!roles || !roles.length) {
            return '<span class="text-xs text-[#7A7E84]">—</span>';
        }
        const chips = roles.map(r => {
            if (r.direct) {
                const tip = r.via.length ? hfT('Assigned directly, also via {groups}', { groups: r.via.join(', ') }) : hfT('Assigned directly');
                return `<span class="hf-role-chip" title="${esc(tip)}">${esc(r.name)}</span>`;
            }
            const via = r.via.length > 1 ? hfT('via {group} +{n}', { group: r.via[0], n: r.via.length - 1 }) : hfT('via {group}', { group: r.via[0] });
            return `<span class="hf-role-chip is-inherited" title="${esc(hfT('Via work group: {groups}', { groups: r.via.join(', ') }))}">${esc(r.name)}<span class="hf-role-via">${esc(via)}</span></span>`;
        }).join('');
        const extra = total > roles.length ? `<span class="hf-more-btn">${hfT('+{n} more', { n: total - roles.length })}</span>` : '';
        return `<a href="${buildUserUrl(`${rowId}/#roles`)}" class="hf-member-link flex flex-wrap gap-1.5">${chips}${extra}</a>`;
    };

    let neverLoggedIn = false;
    let table = $('#user_table').DataTable({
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
            url: buildUserUrl('ajax/'),
            type: 'GET',
            data: function (d) { d.never_logged_in = neverLoggedIn ? '1' : ''; },
        },
        columns: [
            {
                data: 'full_name',
                responsivePriority: 1,
                name: 'full_name',
                render: function (data, type, row) {
                    return `
                    <div class="flex items-start gap-3">
                        <div class="w-9 h-9 bg-[#EAECEE] border border-[#DFE1E4] rounded flex items-center justify-center text-xs font-bold shrink-0">${esc(initials(data || row.username))}</div>
                        <div>
                            <div class="flex items-center gap-2 flex-wrap">
                                <a href="${buildUserUrl(`${row.id}/`)}" class="text-sm font-semibold text-[#1D1F23] hover:text-[#4A6CC4] hover:underline">${esc(data || row.username)}</a>
                                ${row.is_superuser ? `<span class="hf-admin-tag" title="${esc(hfT('Superuser: full access to every page, regardless of roles'))}">${esc(hfT('Admin'))}</span>` : ''}
                            </div>
                            <div class="text-[11px] text-[#7A7E84] mt-0.5">${esc(row.email || row.username)}</div>
                        </div>
                    </div>`;
                }
            },
            {
                data: 'groups',
                name: 'groups',
                orderable: false,
                render: function (data, type, row) { return renderTags(data, row.group_total, 'groups', row.id); }
            },
            {
                data: 'roles',
                name: 'roles',
                orderable: true,
                render: function (data, type, row) { return renderRoles(data, row.role_total, row.id); }
            },
            {
                data: 'status',
                name: 'status',
                render: function (data) {
                    const isActive = data === 'Active';
                    return `<div class="flex items-center gap-2"><span class="w-1.5 h-1.5 rounded-full ${isActive ? 'bg-[#10B981]' : 'bg-[#7A7E84]'}"></span><span class="text-xs font-medium ${isActive ? '' : 'text-[#7A7E84]'}">${data ? hfT(data) : ''}</span></div>`;
                }
            },
            {
                data: 'date_joined',
                name: 'date_joined',
                orderable: true,
                render: function (data) {
                    return data
                        ? `<span class="text-[11px] font-medium text-[#1D1F23]/90">${data}</span>`
                        : '<span class="text-xs text-[#7A7E84]">—</span>';
                }
            },
            {
                data: 'last_login',
                name: 'last_login',
                orderable: true,
                render: function (data) {
                    return data
                        ? `<span class="text-[11px] font-medium text-[#1D1F23]/90">${data}</span>`
                        : `<span class="text-xs text-[#7A7E84]">${hfT('Never logged in')}</span>`;
                }
            },
            {
                data: null,
                responsivePriority: 1,
                orderable: false,
                searchable: false,
                className: 'hf-actions-cell',
                render: function (data, type, row) {
                    const toggleUrl = buildUserUrl(`${row.id}/toggle-active/`);
                    const deleteUrl = buildUserUrl(`${row.id}/delete/`);
                    const editUrl = buildUserUrl(`${row.id}/edit/`);
                    const sendUrl = buildUserUrl(`${row.id}/send-credentials/`);
                    const isActive = row.status === 'Active';
                    const label = (row.full_name || row.username || '').replace(/'/g, "\\'");
                    const mailArg = esc(row.email || '').replace(/'/g, "\\'");
                    return `
                    <form id="toggle-form-${row.id}" method="POST" action="${toggleUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <form id="send-form-${row.id}" method="POST" action="${sendUrl}" style="display:inline;">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    </form>
                    <a href="${editUrl}" class="hf-action-btn edit" title="${hfT('Edit')}"><i class="far fa-edit"></i></a>
                    ${row.email
                        ? `<button type="button" class="hf-action-btn mail" onclick="confirmSendCredentials(${row.id}, '${label}', '${mailArg}')" title="${hfT('Send login email')}"><i class="far fa-envelope"></i></button>`
                        : `<button type="button" class="hf-action-btn mail" disabled title="${hfT('No email address on this user')}"><i class="far fa-envelope"></i></button>`}
                    <button type="button" class="hf-action-btn ${isActive ? 'success' : 'muted'}" onclick="confirmToggleUser(${row.id}, '${label}', ${isActive})" title="${isActive ? hfT('Deactivate') : hfT('Activate')}">
                        <i class="fas ${isActive ? 'fa-user-check' : 'fa-user-slash'}"></i>
                    </button>
                    <button type="button" class="hf-action-btn delete" onclick="confirmDeleteUser(${row.id}, '${label}')" title="${hfT('Delete')}"><i class="far fa-trash-alt"></i></button>`;
                }
            }
        ],
        dom: 'rt<"hf-table-footer"ip>',
        language: {
            paginate: { first: hfT('First'), last: hfT('Last'), previous: hfT('Previous'), next: hfT('Next') },
            info: hfT('Showing _START_ to _END_ of _TOTAL_ users'),
            infoFiltered: hfT('(filtered from _MAX_ total)'),
            zeroRecords: hfT('No matching users'),
            infoEmpty: hfT('No users found'),
        },
        pageLength: 10,
    });

    let searchTimer = null;
    $('#user-search').on('keyup', function () {
        clearTimeout(searchTimer);
        const val = this.value;
        searchTimer = setTimeout(() => table.search(val).draw(), 250);
    });

    $('#user-status-toggle button').on('click', function () {
        $('#user-status-toggle button').removeClass('active');
        $(this).addClass('active');
        table.column(3).search($(this).data('value') || '', false, false).draw();
    });

    // "Never logged in" toggle; combines with the status filter and search.
    $('#user-never-login').on('click', function () {
        neverLoggedIn = !neverLoggedIn;
        $(this).toggleClass('active', neverLoggedIn).attr('aria-pressed', neverLoggedIn);
        table.draw();
    });

});

function confirmDeleteUser(id, name) {
    Swal.fire({
        title: hfT('Delete user "{name}"?', { name }),
        text: hfT('This permanently removes the account and its group/role membership. This cannot be undone.'),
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

function confirmToggleUser(id, name, isActive) {
    Swal.fire({
        title: isActive ? hfT('Deactivate "{name}"?', { name }) : hfT('Activate "{name}"?', { name }),
        text: isActive
            ? hfT('The user will no longer be able to log in. Their groups and roles are kept as-is.')
            : hfT('The user will regain access with their previously assigned groups and roles.'),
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

function confirmSendCredentials(id, name, email) {
    Swal.fire({
        title: hfT('Send login email to "{name}"?', { name }),
        html: hfT('A new password will be generated and emailed to {email}.', { email: '<b>' + email + '</b>' }) + '<br>'
            + hfT('Their current password stops working, and they must set their own at next sign-in.'),
        icon: 'question',
        showCancelButton: true,
        confirmButtonColor: '#4A6CC4',
        cancelButtonColor: '#aaa',
        confirmButtonText: hfT('Yes, send it'),
        cancelButtonText: hfT('Cancel'),
    }).then((result) => {
        if (result.isConfirmed) {
            document.getElementById(`send-form-${id}`).submit();
        }
    });
}
