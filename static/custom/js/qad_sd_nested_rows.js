// QAD Sales & Distribution: expand a header row of a DataTable into its detail
// lines. Each toggle button carries the detail-lines fragment URL in data-url.
// Texts are passed in by the template so they follow the translation module.
window.QadSdNestedRows = (function () {
  const defaultTexts = {
    loading: 'Loading detail lines...',
    failed: 'Failed to load detail lines.',
    expandAll: 'Expand all',
    collapseAll: 'Collapse all',
  }

  const escapeHtml = (text) => $('<div>').text(text).html()

  function attach(table, $table, $toolbar, texts) {
    const labels = Object.assign({}, defaultTexts, texts)
    const cache = {}

    const setOpen = (button, $row, open) => {
      button.setAttribute('aria-expanded', open ? 'true' : 'false')
      $row.toggleClass('qad-sd-open', open)
    }

    const showChild = (row, html) => row.child(html, 'qad-sd-child').show()

    const toggleRow = (button) => {
      const $row = $(button).closest('tr')
      const row = table.row($row)
      if (row.child.isShown()) {
        row.child.hide()
        setOpen(button, $row, false)
        return
      }
      const url = button.dataset.url
      setOpen(button, $row, true)
      if (cache[url]) {
        showChild(row, cache[url])
        return
      }
      showChild(row, '<div class="qad-sd-detail-empty"><i class="fas fa-spinner fa-spin mr-1"></i>' + escapeHtml(labels.loading) + '</div>')
      fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' }, credentials: 'same-origin' })
        .then((response) => {
          if (!response.ok) throw new Error(response.status)
          return response.text()
        })
        .then((html) => {
          cache[url] = html
          if (row.child.isShown()) showChild(row, html)
        })
        .catch(() => {
          if (row.child.isShown()) showChild(row, '<div class="alert alert-danger mb-0">' + escapeHtml(labels.failed) + '</div>')
        })
    }

    $table.on('click', 'button.qad-sd-toggle', function (event) {
      event.preventDefault()
      event.stopPropagation()
      toggleRow(this)
    })

    if ($toolbar && $toolbar.length) {
      $toolbar.on('click', 'button[data-qad-sd]', function () {
        const expand = this.dataset.qadSd === 'expand'
        $table.find('tbody button.qad-sd-toggle').each(function () {
          const isOpen = this.getAttribute('aria-expanded') === 'true'
          if (isOpen !== expand) toggleRow(this)
        })
      })
    }
  }

  function toolbar(texts) {
    const labels = Object.assign({}, defaultTexts, texts)
    return $(
      '<div class="qad-sd-toolbar">' +
        '<button type="button" class="qad-sd-tool" data-qad-sd="expand"><i class="fas fa-plus-square mr-1"></i>' + escapeHtml(labels.expandAll) + '</button>' +
        '<button type="button" class="qad-sd-tool" data-qad-sd="collapse"><i class="fas fa-minus-square mr-1"></i>' + escapeHtml(labels.collapseAll) + '</button>' +
      '</div>'
    )
  }

  return { attach, toolbar }
})()
