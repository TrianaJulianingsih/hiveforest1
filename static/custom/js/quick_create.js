// quick_create.js — "New group / user / role" popups for picklist forms.
// Button: <button data-quick-create="group|user|role" data-url="..." data-target="#picklist-id">; the new row lands ticked.
$(document).ready(function () {
    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const csrf = () => document.querySelector('meta[name="csrf-token"]').content;
    const avatarText = (s) => esc(String(s || '').slice(0, 2).toUpperCase());

    function postJson(url, fields, fallbackError) {
        return fetch(url, {
            method: 'POST',
            headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' },
            body: new URLSearchParams(fields),
        })
            .then(r => r.json())
            .then(data => {
                if (!data.ok) throw new Error(data.error || fallbackError);
                return data;
            })
            .catch(err => Swal.showValidationMessage(err.message));
    }

    function addTickedRow($list, html, search) {
        const $row = $(html).attr('data-search', search);
        $list.find('.uf-picklist-body .uf-empty:not(.uf-picklist-noresult)').remove();
        $list.find('.uf-picklist-search').val('');
        $list.find('.uf-picklist-body').prepend($row);
        $row.find('input').trigger('change');
        $list.find('.uf-picklist-search').trigger('input');
        $list.find('.uf-picklist-body').scrollTop(0);
    }

    const KINDS = {
        group: {
            title: () => hfT('New group'),
            confirm: () => hfT('Create group'),
            failed: () => hfT('Could not create group'),
            html: `
                <div class="uf-swal-form">
                    <label for="swal-group-name">${hfT('Group name')} <span style="color:#DC2626">*</span></label>
                    <input id="swal-group-name" class="swal2-input" placeholder="${hfT('e.g.')} CIBG Sales-AM" maxlength="150">
                    <label for="swal-group-dept">${hfT('Department')}</label>
                    <input id="swal-group-dept" class="swal2-input" placeholder="${hfT('Optional')}" maxlength="100">
                    <p>${hfT('Members can be added later from the Group page.')}</p>
                </div>`,
            open: () => document.getElementById('swal-group-name').focus(),
            fields: (val) => {
                const f = { name: val('swal-group-name'), department: val('swal-group-dept') };
                return f.name ? f : hfT('Group name is required');
            },
            row: ({ id, name, department }, rich) => [`
                <label class="uf-picklist-row checked">
                    <span class="uf-check"><input type="checkbox" name="group" value="${id}" checked><span class="uf-checkmark"></span></span>
                    ${rich ? `<span class="uf-row-avatar square">${avatarText(name)}</span>` : ''}
                    <span class="uf-row-main">
                        <span class="uf-row-title">${esc(name)}</span>
                        ${department ? `<span class="uf-row-sub">${esc(department)}</span>` : ''}
                    </span>
                    <span class="uf-col-right uf-row-code"><i class="fas fa-users"></i> 0</span>
                </label>`, `${name} ${department || ''}`],
            done: ({ name }) => hfT('"{name}" was created and ticked.', { name }),
        },
        user: {
            title: () => hfT('New user'),
            confirm: () => hfT('Create user'),
            failed: () => hfT('Could not create user'),
            html: `
                <div class="uf-swal-form">
                    <div class="uf-swal-row uf-swal-row-even">
                        <div>
                            <label for="swal-user-first">${hfT('First name')} <span style="color:#DC2626">*</span></label>
                            <input id="swal-user-first" class="swal2-input" maxlength="150">
                        </div>
                        <div>
                            <label for="swal-user-last">${hfT('Last name')} <span style="color:#DC2626">*</span></label>
                            <input id="swal-user-last" class="swal2-input" maxlength="150">
                        </div>
                    </div>
                    <label for="swal-user-email">${hfT('Email')} <span style="color:#DC2626">*</span></label>
                    <input id="swal-user-email" type="email" class="swal2-input" placeholder="name@ho.otsuka.co.id" maxlength="254">
                    <label for="swal-user-username">${hfT('Username')} <span style="color:#DC2626">*</span></label>
                    <input id="swal-user-username" class="swal2-input" maxlength="150">
                    <label class="uf-swal-check"><input id="swal-user-send" type="checkbox" checked> ${hfT('Email login details to the user')}</label>
                    <p>${hfT('A password is generated automatically. The user must set their own at first sign-in.')}</p>
                </div>`,
            open: () => {
                const email = document.getElementById('swal-user-email');
                const username = document.getElementById('swal-user-username');
                // Username follows the email until edited by hand.
                email.addEventListener('input', () => {
                    if (!username.dataset.touched) username.value = email.value.trim();
                });
                username.addEventListener('input', () => { username.dataset.touched = '1'; });
                document.getElementById('swal-user-first').focus();
            },
            fields: (val) => {
                const f = {
                    first_name: val('swal-user-first'),
                    last_name: val('swal-user-last'),
                    email: val('swal-user-email'),
                    username: val('swal-user-username'),
                    send_credentials: document.getElementById('swal-user-send').checked ? 'on' : '',
                };
                return (f.first_name && f.last_name && f.email && f.username) ? f
                    : hfT('First name, last name, email and username are required');
            },
            row: ({ id, name, username, email, first_name, last_name }, rich) => [`
                <label class="uf-picklist-row checked">
                    <span class="uf-check"><input type="checkbox" name="user" value="${id}" checked><span class="uf-checkmark"></span></span>
                    ${rich ? `<span class="uf-row-avatar">${esc(((first_name || '')[0] || '') + ((last_name || '')[0] || '')).toUpperCase()}</span>` : ''}
                    <span class="uf-row-main">
                        <span class="uf-row-title">${esc(name)}</span>
                        <span class="uf-row-sub">${esc(email || username)}</span>
                    </span>
                    ${rich ? `<span class="uf-col-right uf-row-code">${esc(username)}</span>` : ''}
                </label>`, `${name} ${username} ${email || ''}`],
            done: ({ name, email, emailed }) => emailed
                ? hfT('"{name}" was created and ticked. Login details were emailed to {email}.', { name, email })
                : hfT('"{name}" was created and ticked. No email was sent.', { name }),
        },
        role: {
            title: () => hfT('New role'),
            confirm: () => hfT('Create role'),
            failed: () => hfT('Could not create role'),
            html: `
                <div class="uf-swal-form">
                    <label for="swal-role-name">${hfT('Role name')} <span style="color:#DC2626">*</span></label>
                    <input id="swal-role-name" class="swal2-input" placeholder="${hfT('e.g.')} CIBG Sales Admin" maxlength="100">
                    <div class="uf-swal-row">
                        <div>
                            <label for="swal-role-initial">${hfT('Initial')} <span style="color:#DC2626">*</span></label>
                            <input id="swal-role-initial" class="swal2-input" placeholder="${hfT('e.g.')} CSA" maxlength="12">
                        </div>
                        <div>
                            <label for="swal-role-short">${hfT('Shortname')} <span style="color:#DC2626">*</span></label>
                            <input id="swal-role-short" class="swal2-input" placeholder="${hfT('e.g.')} CIBG Sales Adm" maxlength="20">
                        </div>
                    </div>
                    <label for="swal-role-desc">${hfT('Description')}</label>
                    <input id="swal-role-desc" class="swal2-input" placeholder="${hfT('Optional')}" maxlength="255">
                    <p>${hfT('The role code is assigned automatically. The new role starts with no access; set it later from the Role page.')}</p>
                </div>`,
            open: () => {
                const toInitial = v => v.trim().split(/\s+/).filter(Boolean).map(w => w[0].toUpperCase()).join('').slice(0, 4);
                const nameEl = document.getElementById('swal-role-name');
                const initialEl = document.getElementById('swal-role-initial');
                const shortEl = document.getElementById('swal-role-short');
                initialEl.addEventListener('input', () => { initialEl.dataset.touched = '1'; });
                shortEl.addEventListener('input', () => { shortEl.dataset.touched = '1'; });
                nameEl.addEventListener('input', () => {
                    if (!initialEl.dataset.touched) initialEl.value = toInitial(nameEl.value);
                    if (!shortEl.dataset.touched) shortEl.value = nameEl.value.trim().slice(0, 20);
                });
                nameEl.focus();
            },
            fields: (val) => {
                const f = {
                    name: val('swal-role-name'),
                    initial: val('swal-role-initial'),
                    shortname: val('swal-role-short'),
                    description: val('swal-role-desc'),
                };
                return (f.name && f.initial && f.shortname) ? f : hfT('Role name, initial and shortname are required');
            },
            row: ({ id, name, code, initial }, rich) => [`
                <label class="uf-picklist-row checked">
                    <span class="uf-check"><input type="checkbox" name="role" value="${id}" checked><span class="uf-checkmark"></span></span>
                    ${rich ? `<span class="uf-row-avatar square">${avatarText(initial || name)}</span>` : ''}
                    <span class="uf-row-main">
                        <span class="uf-row-title">${esc(name)}</span>
                        <span class="uf-row-sub">${esc(code)}</span>
                    </span>
                    <span class="uf-col-right uf-row-code"><i class="fas fa-users"></i> 0</span>
                </label>`, `${name} ${code}`],
            done: ({ name, code }) => hfT('"{name}" ({code}) was created and ticked.', { name, code }),
        },
    };

    $('[data-quick-create]').on('click', function () {
        const kind = KINDS[$(this).data('quick-create')];
        const url = $(this).data('url');
        const $list = $($(this).data('target'));
        const val = (id) => document.getElementById(id).value.trim();
        Swal.fire({
            title: kind.title(),
            html: kind.html,
            showCancelButton: true,
            confirmButtonText: kind.confirm(),
            cancelButtonText: hfT('Cancel'),
            confirmButtonColor: '#4A6CC4',
            cancelButtonColor: '#aaa',
            focusConfirm: false,
            showLoaderOnConfirm: true,
            didOpen: kind.open,
            preConfirm: () => {
                const fields = kind.fields(val);
                if (typeof fields === 'string') {
                    Swal.showValidationMessage(fields);
                    return false;
                }
                return postJson(url, fields, kind.failed())
                    .then(data => data && Object.assign({}, fields, data));
            },
            allowOutsideClick: () => !Swal.isLoading(),
        }).then(result => {
            if (!result.isConfirmed || !result.value) return;
            // Match the list's look: rows with avatars get an avatar too.
            const rich = $list.find('.uf-picklist-row .uf-row-avatar').length > 0;
            const [html, search] = kind.row(result.value, rich);
            addTickedRow($list, html, search);
            Swal.fire({ icon: 'success', title: hfT('Created'), text: kind.done(result.value), timer: 2400, showConfirmButton: false });
        });
    });
});
