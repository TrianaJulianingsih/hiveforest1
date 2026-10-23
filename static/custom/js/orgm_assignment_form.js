// orgm_assignment_form.js — assignment form: suggest movement type / employment status from the employee's
// previous assignment (same rule as on save) until the user picks one themselves, and show who holds the chosen
// position today (saving replaces them unless "keep" is picked).
$(function () {
    const form = document.querySelector('.orgm-form[data-suggest-url]');
    if (!form) return;
    const $move = $('#id_movement_type'), $status = $('#id_employment_status');
    const isNew = !form.dataset.exclude;
    const touched = { move: !isNew && !!$move.val(), status: !isNew };
    const label = (sel, value) => $(sel).find('option').filter((i, o) => o.value === value).text();
    const $hint = $('<p class="uf-hint" id="orgm-move-hint"></p>').insertAfter($move.closest('.uf-field').children('select, .select2-container').last());

    const $holder = $('#id_holder_action'), $holderField = $holder.closest('.uf-field');
    const $holderHint = $('<p class="uf-hint"></p>').appendTo($holderField);
    $holderField.prop('hidden', true);
    let seat = { holders: [], ends: '' };
    const startPosition = $('#id_position').val() || '';
    function showSeat() {
        // Editing: only a move to another position replaces anyone (same rule as on save)
        const holders = !isNew && ($('#id_position').val() || '') === startPosition ? [] : seat.holders;
        $holderField.prop('hidden', !holders.length);
        if (holders.length && window.hfSelect) window.hfSelect($holderField);  // was hidden when the page styled its dropdowns
        $holderHint.text(!holders.length ? '' : [hfT('Currently held by {names}.', { names: holders.join(', ') }),
            $holder.val() === 'keep' ? '' : hfT('Replacing ends their assignment on {date}.', { date: seat.ends })].join(' ').trim());
    }
    $holder.on('change', showSeat);

    $move.on('select2:select', () => { touched.move = true; });
    $status.on('select2:select', () => { touched.status = true; });

    let seq = 0;
    function suggest(seatOnly) {
        const employee = $('#id_employee').val() || '';
        const q = new URLSearchParams({ employee, position: $('#id_position').val() || '', site: $('#id_site').val() || '',
            effective: $('#id_effective').val() || '', exclude: form.dataset.exclude || '' });
        const mine = ++seq;
        fetch(`${form.dataset.suggestUrl}?${q}`, { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then((r) => (r.ok ? r.json() : null))
            .then((d) => {
                if (!d || mine !== seq) return;
                seat = { holders: d.holders || [], ends: d.ends || '' };
                showSeat();
                if (seatOnly) return;
                if (!employee) { $hint.text(''); return; }
                if (!touched.move) $move.val(d.movement_type || '').trigger('change.select2');
                if (!touched.status && d.employment_status) $status.val(d.employment_status).trigger('change.select2');
                const p = d.previous;
                const name = d.movement_type ? label($move, d.movement_type) : hfT('No change');
                $hint.text(p
                    ? hfT('Suggested: {type}, compared with {position}', { type: name, position: [p.position, p.level != null ? 'L' + p.level : '', p.site].filter(Boolean).join(' · ') })
                    : hfT('Suggested: {type} (first assignment)', { type: name }));
            })
            .catch(() => {});
    }
    $('#id_employee, #id_position, #id_site, #id_effective').on('change', () => suggest(false));
    suggest(!isNew);  // editing: keep the saved movement type, only look up the seat
});
