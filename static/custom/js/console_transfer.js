// console_transfer.js — Export dropdown (CSV/Excel/PDF) and Import popup for the Users, Groups and Roles lists.
// Markup comes from base/console/_transfer_actions.html. PDF uses pdfmake, loaded in main.html.
$(document).ready(function () {
    const esc = (v) => $('<div>').text(v == null ? '' : String(v)).html();
    const csrf = () => document.querySelector('meta[name="csrf-token"]').content;

    // Whole sentences per entity so translators never have to stitch nouns into a phrase.
    const IMPORT_HELP = {
        user: {
            title: () => hfT('Import users'),
            fill: () => hfT('Download the Excel template and fill in one user per row.'),
            rules: () => hfT('First name, last name, username and email are required. Separate several work groups or roles with “;”. Roles can be a name or a code.'),
            skip: () => hfT('Upload it as .xlsx or .csv. Usernames that already exist are skipped, never overwritten.'),
            done: (n) => (n === 1 ? hfT('1 user imported') : hfT('{n} users imported', { n })),
            none: () => hfT('No new users'),
            sendEmail: true,
        },
        group: {
            title: () => hfT('Import groups'),
            fill: () => hfT('Download the Excel template and fill in one group per row.'),
            rules: () => hfT('Group name is required. Members are usernames or emails of active users, and linked roles are names or codes, separated with “;”.'),
            skip: () => hfT('Upload it as .xlsx or .csv. Group names that already exist are skipped, never overwritten.'),
            done: (n) => (n === 1 ? hfT('1 group imported') : hfT('{n} groups imported', { n })),
            none: () => hfT('No new groups'),
        },
        role: {
            title: () => hfT('Import roles'),
            fill: () => hfT('Download the Excel template and fill in one role per row.'),
            rules: () => hfT('Role name, initial and shortname are required. Codes are assigned automatically. Functional groups and users (usernames or emails) are separated with “;”. Set each role’s access afterwards on its page.'),
            skip: () => hfT('Upload it as .xlsx or .csv. Role names that already exist are skipped, never overwritten.'),
            done: (n) => (n === 1 ? hfT('1 role imported') : hfT('{n} roles imported', { n })),
            none: () => hfT('No new roles'),
        },
    };

    // ----- Export
    $('[data-transfer-export]').each(function () {
        const $root = $(this);
        const $menu = $root.find('.hf-export-menu');
        const table = () => $($root.data('table')).DataTable();
        const setOpen = (open) => {
            $menu.prop('hidden', !open);
            $root.toggleClass('open', open);
            $root.find('.hf-export-btn').attr('aria-expanded', open);
        };
        $root.find('.hf-export-btn').on('click', (e) => { e.stopPropagation(); setOpen($menu.prop('hidden')); });
        $(document).on('click', (e) => { if (!$root[0].contains(e.target)) setOpen(false); });
        $(document).on('keydown', (e) => { if (e.key === 'Escape') setOpen(false); });

        // Same search / filters / sort the table is showing.
        const exportUrl = (fmt) => `${$root.data('url')}?${$.param(Object.assign({}, table().ajax.params(), { fmt }))}`;

        $menu.on('click', 'button[data-fmt]', function () {
            const fmt = $(this).data('fmt');
            setOpen(false);
            if (fmt !== 'pdf') {
                window.location.href = exportUrl(fmt);
                return;
            }
            const $btn = $(this).prop('disabled', true);
            fetch(exportUrl('json'), { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
                .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
                .then(({ title, headers, rows, filename }) => {
                    // pdfmake can't wrap a word without spaces (emails, codes): give long ones break points
                    const wrap = (v) => String(v == null ? '' : v).replace(/\S{18,}/g, (w) => w.replace(/([@._\-\/])/g, '$1\u200B'));
                    const body = [headers.map(h => ({ text: hfT(h), style: 'th' }))].concat(rows.map(r => r.map(wrap)));
                    // Each column first gets room for its longest unbreakable word (dates, statuses, header words), then the
                    // rest of the page is shared by content length (capped, so one long position can't take it all).
                    const cells = (i) => rows.map(r => String(r[i] == null ? '' : r[i]));
                    const longestWord = (texts) => Math.max(0, ...texts.map(t => Math.max(0, ...wrap(t).split(/[\s\u200B]+/).map(w => w.length))));
                    const CHAR = 4.2;  // ~pt per character at the 7.5pt font
                    const minW = headers.map((h, i) => Math.max(longestWord([hfT(h)]) * CHAR * 1.15,  // headers are bold
                        Math.min(longestWord(cells(i)), 18) * CHAR));
                    const extra = headers.map((h, i) => Math.max(Math.min(Math.max(0, ...cells(i).map(t => t.length)), 30) * CHAR - minW[i], 0));
                    const usable = 842 - 24 - 24 - headers.length * 9 - 1;  // A4 landscape minus margins, cell padding, lines
                    const spare = Math.max(usable - minW.reduce((a, b) => a + b, 0), 0);
                    const extraTotal = extra.reduce((a, b) => a + b, 0) || 1;
                    const widths = minW.map((m, i) => Math.floor(m + (spare * extra[i]) / extraTotal));
                    pdfMake.createPdf({
                        pageOrientation: 'landscape',
                        pageSize: 'A4',
                        pageMargins: [24, 40, 24, 32],
                        content: [
                            { text: hfT(title), style: 'title' },
                            { text: hfT('{n} rows · exported {date}', { n: rows.length, date: new Date().toLocaleString() }), style: 'sub' },
                            {
                                table: { headerRows: 1, widths, body },
                                layout: {
                                    fillColor: (i) => (i === 0 ? '#4A6CC4' : (i % 2 === 0 ? '#F6F7F9' : null)),
                                    hLineColor: () => '#E4E6EA',
                                    vLineColor: () => '#E4E6EA',
                                },
                            },
                        ],
                        styles: {
                            title: { fontSize: 15, bold: true, margin: [0, 0, 0, 2] },
                            sub: { fontSize: 8, color: '#7A7E84', margin: [0, 0, 0, 10] },
                            th: { bold: true, color: '#FFFFFF' },
                        },
                        defaultStyle: { fontSize: 7.5 },
                        footer: (page, pages) => ({ text: `${page} / ${pages}`, alignment: 'right', fontSize: 7, color: '#7A7E84', margin: [0, 8, 24, 0] }),
                    }).download(filename);
                })
                .catch(err => Swal.fire({ icon: 'error', title: hfT('Export failed'), text: err.message }))
                .finally(() => $btn.prop('disabled', false));
        });
    });

    // ----- Import: the server validates every row before saving anything.
    $('[data-transfer-import]').on('click', function () {
        const help = IMPORT_HELP[$(this).data('entity')];
        const url = $(this).data('url');
        const templateUrl = $(this).data('template-url');
        Swal.fire({
            title: help.title(),
            width: 560,
            html: `
                <div class="uf-swal-form">
                    <ol class="uf-import-steps">
                        <li><a href="${templateUrl}">${help.fill()}</a></li>
                        <li>${help.rules()}</li>
                        <li>${help.skip()}</li>
                    </ol>
                    <label for="swal-import-file">${hfT('File')} <span style="color:#DC2626">*</span></label>
                    <label class="uf-file" for="swal-import-file">
                        <input id="swal-import-file" type="file" accept=".xlsx,.csv">
                        <span class="uf-file-btn">${hfT('Choose file')}</span>
                        <span class="uf-file-name">${hfT('No file chosen')}</span>
                    </label>
                    ${help.sendEmail ? `
                    <label class="uf-swal-check"><input id="swal-import-send" type="checkbox" checked> ${hfT('Email login details to each new user')}</label>
                    <p>${hfT('Passwords are generated automatically. Users must set their own at first sign-in.')}</p>` : ''}
                </div>`,
            showCancelButton: true,
            confirmButtonText: hfT('Import'),
            cancelButtonText: hfT('Cancel'),
            confirmButtonColor: '#4A6CC4',
            cancelButtonColor: '#aaa',
            focusConfirm: false,
            showLoaderOnConfirm: true,
            didOpen: (popup) => {
                // Show the chosen file name in the custom picker; start focus on the picker, not the template link.
                const input = popup.querySelector('#swal-import-file');
                input.addEventListener('change', () => {
                    const f = input.files[0];
                    popup.querySelector('.uf-file').classList.toggle('has-file', !!f);
                    popup.querySelector('.uf-file-name').textContent = f ? f.name : hfT('No file chosen');
                });
                input.focus();
            },
            preConfirm: () => {
                const file = document.getElementById('swal-import-file').files[0];
                if (!file) {
                    Swal.showValidationMessage(hfT('Choose a .xlsx or .csv file'));
                    return false;
                }
                const body = new FormData();
                body.append('file', file);
                const send = document.getElementById('swal-import-send');
                if (send && send.checked) body.append('send_credentials', 'on');
                return fetch(url, { method: 'POST', headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' }, body })
                    .then(r => r.json())
                    .then(data => {
                        if (!data.ok && !data.errors) throw new Error(data.error || hfT('Import failed'));
                        return data;
                    })
                    .catch(err => Swal.showValidationMessage(err.message));
            },
            allowOutsideClick: () => !Swal.isLoading(),
        }).then(result => {
            if (!result.isConfirmed || !result.value) return;
            const data = result.value;
            if (!data.ok) {
                const more = data.error_total > data.errors.length
                    ? `<p style="font-size:0.8rem;color:#7A7E84;margin-top:0.5rem">${hfT('…and {n} more.', { n: data.error_total - data.errors.length })}</p>` : '';
                Swal.fire({
                    icon: 'error',
                    title: hfT('Nothing was imported'),
                    width: 620,
                    html: `${hfT('Fix these rows in your file and import again.')}
                        <ul class="uf-import-errors">${data.errors.map(e => `<li><b>${hfT('Row {n}', { n: e.row })}</b>${esc(e.message)}</li>`).join('')}</ul>${more}`,
                    confirmButtonColor: '#4A6CC4',
                });
                return;
            }
            const n = data.created;
            const skipped = data.skipped.length
                ? `<br><span style="font-size:0.85rem;color:#7A7E84">${hfT('{n} skipped because they already exist: {names}', { n: data.skipped.length, names: esc(data.skipped.slice(0, 10).join(', ')) + (data.skipped.length > 10 ? '…' : '') })}</span>`
                : '';
            let note = '';
            if (n && help.sendEmail) note = data.emailed ? hfT('Login details were emailed to each new user.') : hfT('No emails were sent.');
            Swal.fire({
                icon: n ? 'success' : 'info',
                title: n ? help.done(n) : help.none(),
                html: note + skipped,
                confirmButtonColor: '#4A6CC4',
            }).then(() => { if (n) window.location.reload(); });
        });
    });
});
