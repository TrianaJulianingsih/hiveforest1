// user_form_wizard.js — single-page Add/Edit User form (Account, Work Groups, Roles + live access preview)
$(document).ready(function () {
    const esc = (s) => $('<div>').text(s == null ? '' : String(s)).html();

    function focusField(el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setTimeout(() => el.reportValidity ? el.reportValidity() : el.focus(), 300);
    }

    // Form is novalidate (custom widgets); point the user at the first missing required field ourselves.
    $('#user-wizard-form').on('submit', function (e) {
        const invalid = this.querySelector(':invalid');
        if (!invalid) return;
        e.preventDefault();
        focusField(invalid);
    });

    // Pressing Enter inside a text field shouldn't submit the form early.
    $('#user-wizard-form').on('keydown', 'input:not([type=submit])', function (e) {
        if (e.key === 'Enter') e.preventDefault();
    });

    // Password reveal
    $('#uf-pw-toggle').on('click', function () {
        const $pw = $('#id_password');
        const show = $pw.attr('type') === 'password';
        $pw.attr('type', show ? 'text' : 'password');
        $(this).find('i').toggleClass('fa-eye', !show).toggleClass('fa-eye-slash', show);
    });

    // Status switch mirrors the hidden is_active <select>.
    function syncStatusSwitch() {
        const on = $('#id_is_active').val() !== 'False';
        $('#uf-status-toggle').toggleClass('on', on).attr('aria-checked', on);
        $('#uf-status-hint').text(on ? hfT('User can sign in and use assigned roles.') : hfT('User is blocked from signing in.'));
    }
    $('#uf-status-toggle').on('click', function () {
        const on = $('#id_is_active').val() !== 'False';
        $('#id_is_active').val(on ? 'False' : 'True').trigger('change');
    });
    $('#id_is_active').on('change', syncStatusSwitch);

    function selectedGroupLabels() {
        return $('input[name="group"]:checked').map(function () {
            return $(this).closest('.uf-picklist-row').find('.uf-row-title').text();
        }).get();
    }

    function selectedRoleLabels() {
        return $('input[name="role"]:checked').map(function () {
            return $(this).closest('.role-card').find('h4').text();
        }).get();
    }

    // Role and group cards each wrap a hidden checkbox (name="role" / name="group"), so the form posts normal checkbox lists.
    $(document).on('click', '.role-card', function (e) {
        e.preventDefault();
        const $checkbox = $(this).find('input[type="checkbox"]');
        const checked = !$checkbox.prop('checked');
        $checkbox.prop('checked', checked).trigger('change');
        $(this).toggleClass('selected', checked);
    });

    function refreshRoleCount() {
        $('#role-selected-count').text(`${$('input[name="role"]:checked').length} selected`);
    }

    // Live card search for the Roles and Work Groups sections.
    function bindCardSearch(inputSel, gridSel, emptySel) {
        let timer = null;
        $(inputSel).on('input', function () {
            clearTimeout(timer);
            const q = this.value.trim().toLowerCase();
            timer = setTimeout(function () {
                let visible = 0;
                $(`${gridSel} .role-card`).each(function () {
                    const match = !q || String($(this).attr('data-search') || '').toLowerCase().includes(q);
                    $(this).toggle(match);
                    if (match) visible++;
                });
                $(emptySel).prop('hidden', visible > 0 || !$(`${gridSel} .role-card`).length);
            }, 150);
        });
    }
    bindCardSearch('#role-card-search', '#role-card-grid', '#role-search-empty');

    // Work Groups checklist: search, All/Selected filter, tick-all for visible rows.
    const $groupList = $('#group-picklist');
    let groupMode = 'all';
    const groupRows = () => $groupList.find('.uf-picklist-row');
    function syncGroupList() {
        groupRows().each(function () { $(this).toggleClass('checked', $(this).find('input').prop('checked')); });
        $('#group-selected-count').text(groupRows().filter('.checked').length);
        const $vis = groupRows().filter(function () { return !this.hidden; });
        const nChecked = $vis.filter('.checked').length;
        const all = $groupList.find('.uf-picklist-all')[0];
        if (all) {
            all.checked = $vis.length > 0 && nChecked === $vis.length;
            all.indeterminate = nChecked > 0 && nChecked < $vis.length;
        }
    }
    function filterGroupList() {
        const q = ($groupList.find('.uf-picklist-search').val() || '').trim().toLowerCase();
        let visible = 0;
        groupRows().each(function () {
            const match = (!q || String($(this).attr('data-search')).toLowerCase().includes(q))
                && (groupMode === 'all' || $(this).hasClass('checked'));
            this.hidden = !match;
            if (match) visible++;
        });
        $groupList.find('.uf-picklist-noresult').prop('hidden', !groupRows().length || visible > 0);
        syncGroupList();
    }
    $groupList.on('input', '.uf-picklist-search', filterGroupList);
    $groupList.on('click', '.uf-picklist-filter button', function () {
        $(this).addClass('active').siblings().removeClass('active');
        groupMode = $(this).data('value');
        filterGroupList();
    });
    $groupList.on('change', '.uf-picklist-all', function () {
        groupRows().filter(function () { return !this.hidden; }).find('input').prop('checked', this.checked);
        syncGroupList();
        refreshConfigSummary();
    });

    function refreshPreview() {
        const roleIds = $('input[name="role"]:checked').map(function () { return this.value; }).get();
        const emptyEl = $('#preview-apps-empty');
        const listEl = $('#preview-apps-list');
        const totalEl = $('#preview-menu-total');

        if (!roleIds.length) {
            emptyEl.text(hfT('No roles selected yet.')).show();
            listEl.empty();
            totalEl.text('0 menu');
            return;
        }

        const params = roleIds.map(id => `role=${encodeURIComponent(id)}`).join('&');
        fetch(`${window.HF_ROLE_ACCESS_PREVIEW_URL}?${params}`, { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then(r => r.json())
            .then(data => {
                totalEl.text(`${data.menu_total} menu${data.menu_total === 1 ? '' : 's'}`);
                if (!data.applications.length) {
                    emptyEl.text(hfT('Selected roles grant no application/menu access yet.')).show();
                    listEl.empty();
                    return;
                }
                emptyEl.hide();
                listEl.html(data.applications.map(app => `
                    <div class="uf-preview-app">
                        <div class="uf-preview-app-head">
                            <span class="uf-truncate">${esc(app.name)}</span>
                            <span class="uf-chip">${app.menu_count} menu</span>
                        </div>
                        <div class="hf-tag-list">
                            ${app.modules.map(m => `<span class="hf-tag-chip">${esc(m.name)} · ${m.count}</span>`).join('')}
                        </div>
                    </div>
                `).join(''));
            })
            .catch(() => {});
    }

    function refreshConfigSummary() {
        const email = $('#id_email').val();
        $('#preview-config-email').text(email || '—').attr('title', email || '');

        const groupLabels = selectedGroupLabels();
        const groupText = groupLabels.length ? groupLabels.join(', ') : '—';
        $('#preview-config-group').text(groupText).attr('title', groupText);

        const roleLabels = selectedRoleLabels();
        const $role = $('#preview-config-role');
        $role.toggleClass('on', roleLabels.length > 0).attr('title', roleLabels.join(', '));
        if (!roleLabels.length) {
            $role.text(hfT('None'));
        } else if (roleLabels.length === 1) {
            $role.text(roleLabels[0]);
        } else {
            $role.text(`${roleLabels[0]} +${roleLabels.length - 1}`);
        }

        const isActive = $('#id_is_active').val() !== 'False';
        $('#preview-config-status').text(isActive ? hfT('Active') : hfT('Inactive'));
        $('#preview-config-status-dot').toggleClass('active', isActive).toggleClass('inactive', !isActive);
    }

    $(document).on('change', 'input[name="role"]', function () {
        refreshPreview();
        refreshConfigSummary();
        refreshRoleCount();
    });
    $(document).on('change', 'input[name="group"]', function () {
        syncGroupList();
        refreshConfigSummary();
    });
    $(document).on('change input', '#id_email, #id_is_active', refreshConfigSummary);

    // "New group" popup: creates the group via JSON, then adds it as a selected card in Work Groups.
    $('#uf-new-group').on('click', function () {
        const url = $(this).data('url');
        Swal.fire({
            title: hfT('New work group'),
            html: `
                <div class="uf-swal-form">
                    <label for="swal-group-name">${hfT('Group name')} <span style="color:#DC2626">*</span></label>
                    <input id="swal-group-name" class="swal2-input" placeholder="${hfT('e.g.')} CIBG Sales-AM" maxlength="150">
                    <label for="swal-group-dept">${hfT('Department')}</label>
                    <input id="swal-group-dept" class="swal2-input" placeholder="${hfT('Optional')}" maxlength="100">
                    <p>${hfT('Members and roles can be added later from the Group page.')}</p>
                </div>`,
            showCancelButton: true,
            confirmButtonText: hfT('Create group'),
            cancelButtonText: hfT('Cancel'),
            confirmButtonColor: '#4A6CC4',
            cancelButtonColor: '#aaa',
            focusConfirm: false,
            showLoaderOnConfirm: true,
            didOpen: () => document.getElementById('swal-group-name').focus(),
            preConfirm: () => {
                const name = document.getElementById('swal-group-name').value.trim();
                const department = document.getElementById('swal-group-dept').value.trim();
                if (!name) {
                    Swal.showValidationMessage(hfT('Group name is required'));
                    return false;
                }
                const body = new URLSearchParams({ name, department });
                return fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content,
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                    body,
                })
                    .then(r => r.json())
                    .then(data => {
                        if (!data.ok) throw new Error(data.error || hfT('Could not create group'));
                        return data;
                    })
                    .catch(err => Swal.showValidationMessage(err.message));
            },
            allowOutsideClick: () => !Swal.isLoading(),
        }).then(result => {
            if (!result.isConfirmed || !result.value) return;
            const { id, name, department } = result.value;
            $('#group-card-none').remove();
            const $row = $(`
                <label class="uf-picklist-row checked">
                    <span class="uf-check"><input type="checkbox" name="group" value="${id}" checked><span class="uf-checkmark"></span></span>
                    <span class="uf-row-avatar square"></span>
                    <span class="uf-row-main">
                        <span class="uf-row-title"></span>
                        <span class="uf-row-sub"></span>
                    </span>
                    <span class="uf-col-right uf-row-code"><i class="fas fa-users"></i> 0</span>
                </label>`);
            $row.find('.uf-row-avatar').text(name.slice(0, 2).toUpperCase());
            $row.find('.uf-row-title').text(name);
            if (department) $row.find('.uf-row-sub').text(department); else $row.find('.uf-row-sub').remove();
            $row.attr('data-search', `${name} ${department || ''}`);
            $('#group-picklist-body').prepend($row);
            $row.find('input[name="group"]').trigger('change');
            Swal.fire({ icon: 'success', title: hfT('Group created'), text: hfT('"{name}" was added to this user\'s work groups.', { name }), timer: 1800, showConfirmButton: false });
        });
    });

    // "New role" popup: creates the role via JSON, then adds it as a selected card in the Roles section.
    $('#uf-new-role').on('click', function () {
        const url = $(this).data('url');
        const roleBase = $(this).data('role-base');
        // Same rule as the Role form's "Auto" button: first letter of each word, max 4.
        const toInitial = v => v.trim().split(/\s+/).filter(Boolean).map(w => w[0].toUpperCase()).join('').slice(0, 4);
        Swal.fire({
            title: hfT('New role'),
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
            showCancelButton: true,
            confirmButtonText: hfT('Create role'),
            cancelButtonText: hfT('Cancel'),
            confirmButtonColor: '#4A6CC4',
            cancelButtonColor: '#aaa',
            focusConfirm: false,
            showLoaderOnConfirm: true,
            didOpen: () => {
                const nameEl = document.getElementById('swal-role-name');
                const initialEl = document.getElementById('swal-role-initial');
                const shortEl = document.getElementById('swal-role-short');
                let initialTouched = false, shortTouched = false;
                initialEl.addEventListener('input', () => { initialTouched = true; });
                shortEl.addEventListener('input', () => { shortTouched = true; });
                nameEl.addEventListener('input', () => {
                    if (!initialTouched) initialEl.value = toInitial(nameEl.value);
                    if (!shortTouched) shortEl.value = nameEl.value.trim().slice(0, 20);
                });
                nameEl.focus();
            },
            preConfirm: () => {
                const name = document.getElementById('swal-role-name').value.trim();
                const initial = document.getElementById('swal-role-initial').value.trim();
                const shortname = document.getElementById('swal-role-short').value.trim();
                const description = document.getElementById('swal-role-desc').value.trim();
                if (!name) { Swal.showValidationMessage(hfT('Role name is required')); return false; }
                if (!initial) { Swal.showValidationMessage(hfT('Initial is required')); return false; }
                if (!shortname) { Swal.showValidationMessage(hfT('Shortname is required')); return false; }
                return fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content,
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                    body: new URLSearchParams({ name, initial, shortname, description }),
                })
                    .then(r => r.json())
                    .then(data => {
                        if (!data.ok) throw new Error(data.error || hfT('Could not create role'));
                        return data;
                    })
                    .catch(err => Swal.showValidationMessage(err.message));
            },
            allowOutsideClick: () => !Swal.isLoading(),
        }).then(result => {
            if (!result.isConfirmed || !result.value) return;
            const { id, name, code } = result.value;
            $('#role-card-none').remove();
            const $card = $(`
                <label class="role-card selected">
                    <input type="checkbox" name="role" value="${id}" checked hidden>
                    <div class="role-card-top">
                        <h4></h4>
                        <span class="role-card-mark"><i class="fas fa-check"></i></span>
                    </div>
                    <p class="role-card-group"><i class="fas fa-code"></i> <span class="code"></span></p>
                    <div class="role-card-meta">
                        <span><i class="fas fa-th-large"></i> 0 apps</span>
                        <span><i class="fas fa-bars"></i> 0 menus</span>
                        <span><i class="fas fa-users"></i> 0</span>
                    </div>
                </label>`);
            $card.find('h4').text(name);
            $card.find('.code').text(code);
            $card.attr('data-search', `${name} ${code}`);
            $('#role-card-grid').prepend($card);
            $card.find('input[name="role"]').trigger('change');
            Swal.fire({
                icon: 'success',
                title: hfT('Role created'),
                html: hfT('"{name}" was selected for this user.', { name: $('<div>').text(name).html() })
                    + `<br><a href="${roleBase}${id}/edit/" target="_blank" rel="noopener">${hfT('Set its access')} &rarr;</a>`,
                confirmButtonColor: '#4A6CC4',
            });
        });
    });

    syncStatusSwitch();
    refreshRoleCount();
    filterGroupList();
    refreshPreview();
    refreshConfigSummary();

    // After a failed save, scroll to the first field the server flagged.
    const $err = $('.uf-field.has-error').first();
    if ($err.length) $err[0].scrollIntoView({ block: 'center' });
});
