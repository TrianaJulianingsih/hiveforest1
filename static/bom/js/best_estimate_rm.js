const BestEstimateRM = {
    activePeriod: null,
    urls: {},
    areas: [],
    grid: [],
    periodColumns: {},
    autoSaveTimers: {},
    pendingEdits: {},

    init() {
        const container = document.querySelector('.rm-dashboard-page');
        if (!container) return;

        this.urls = {
            data: container.dataset.urlData,
            export: container.dataset.urlExport,
            saveDraftTemplate: container.dataset.urlSaveDraft,
            approveTemplate: container.dataset.urlApprove,
            rejectTemplate: container.dataset.urlReject,
        };

        const periodFilter = document.getElementById('rm-period-filter');
        if (periodFilter) {
            this.activePeriod = periodFilter.value;
            this.initMonthPicker();

            periodFilter.addEventListener('change', () => {
                this.activePeriod = periodFilter.value;
                const periodTitle = document.getElementById('rm-period-title');
                if (periodTitle) periodTitle.innerText = this.activePeriod;
                const periodMeta = document.getElementById('rm-period-meta');
                if (periodMeta) periodMeta.innerText = this.activePeriod;
                this.loadDashboard();
            });
        }

        const btnExport = document.getElementById('rm-btn-export');
        if (btnExport) {
            btnExport.addEventListener('click', () => {
                window.location.href = `${this.urls.export}?period=${this.activePeriod}`;
            });
        }

        // Bind table input events for auto-save
        const tableEl = document.querySelector('.rm-table');
        if (tableEl) {
            tableEl.addEventListener('input', (e) => {
                if (e.target.classList.contains('be-rm-input')) {
                    this.handleInput(e.target);
                }
            });
        }

        this.loadDashboard();
    },

    showLoading(show = true) {
        const tbody = document.getElementById('rm-table-tbody');
        if (tbody && show) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="100" class="text-center py-5">
                        <i class="fa fa-spinner fa-spin fa-2x text-primary mb-2"></i>
                        <div>Loading dashboard data...</div>
                    </td>
                </tr>
            `;
        }
    },

    async loadDashboard() {
        this.showLoading(true);
        try {
            const res = await fetch(`${this.urls.data}?period=${this.activePeriod}`);
            const data = await res.json();
            if (data.status === 'success') {
                this.areas = data.areas || [];
                this.grid = data.grid || [];
                this.periodColumns = data.period_columns || {};
                
                this.renderHeader(data.region_info);
                this.renderTableHeaders();
                this.renderTableBody();
                this.syncScrollbars();

                const btnExport = document.getElementById('rm-btn-export');
                if (btnExport) {
                    btnExport.disabled = !data.all_approved;
                }
            } else {
                toastr.error(data.message || 'Gagal memuat data dashboard.');
            }
        } catch (err) {
            toastr.error('Terjadi kesalahan sistem: ' + (err.message || err));
            console.error(err);
        }
    },

    initMonthPicker() {
        const input = document.getElementById('rm-period-filter');
        const trigger = document.getElementById('rm-period-picker-trigger');
        const popover = document.getElementById('rm-month-popover');
        const yearLabel = document.getElementById('rm-year-label');
        const prevBtn = document.getElementById('rm-year-prev');
        const nextBtn = document.getElementById('rm-year-next');
        const monthGrid = document.getElementById('rm-month-grid');

        if (!input || !popover || !yearLabel || !monthGrid) return;

        const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
        let [currentYear, currentMonth] = (input.value || new Date().toISOString().slice(0, 7)).split('-').map(Number);
        let viewingYear = currentYear || new Date().getFullYear();

        const renderGrid = () => {
            yearLabel.textContent = viewingYear;
            monthGrid.innerHTML = '';
            monthNames.forEach((name, idx) => {
                const monthNum = idx + 1;
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'hf-month-btn';
                if (viewingYear === currentYear && monthNum === currentMonth) {
                    btn.classList.add('active');
                }
                btn.textContent = name;
                btn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    currentYear = viewingYear;
                    currentMonth = monthNum;
                    const formatted = `${currentYear}-${String(currentMonth).padStart(2, '0')}`;
                    input.value = formatted;
                    popover.style.display = 'none';
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                });
                monthGrid.appendChild(btn);
            });
        };

        const togglePopover = (e) => {
            if (e) e.stopPropagation();
            const isVisible = popover.style.display !== 'none';
            if (isVisible) {
                popover.style.display = 'none';
            } else {
                const parts = (input.value || '').split('-').map(Number);
                if (parts.length === 2 && !isNaN(parts[0])) {
                    currentYear = parts[0];
                    currentMonth = parts[1];
                    viewingYear = currentYear;
                }
                renderGrid();
                popover.style.display = 'block';
            }
        };

        if (trigger) {
            trigger.addEventListener('click', togglePopover);
        } else {
            input.addEventListener('click', togglePopover);
        }

        prevBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            viewingYear--;
            renderGrid();
        });

        nextBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            viewingYear++;
            renderGrid();
        });

        document.addEventListener('click', (e) => {
            if (!popover.contains(e.target) && (!trigger || !trigger.contains(e.target))) {
                popover.style.display = 'none';
            }
        });
    },

    adjustStickyHeaderHeights() {
        const tr1 = document.querySelector('#rm-table-thead tr:nth-child(1)');
        if (!tr1) return;
        const h1 = tr1.offsetHeight || 55;
        
        const tr2Cells = document.querySelectorAll('#rm-table-thead tr:nth-child(2) th');
        tr2Cells.forEach(th => {
            th.style.top = h1 + 'px';
        });
    },

    syncScrollbars() {
        this.adjustStickyHeaderHeights();
        const topWrapper = document.getElementById('rm-scroll-top-wrapper');
        const topDummy = document.getElementById('rm-scroll-top-dummy');
        const bottomWrapper = document.getElementById('rm-table-wrapper');
        const table = document.querySelector('.rm-table');

        if (!topWrapper || !bottomWrapper || !table || !topDummy) return;

        topDummy.style.width = table.scrollWidth + 'px';

        if (!this.scrollListenerBound) {
            this.scrollListenerBound = true;
            topWrapper.addEventListener('scroll', () => {
                if (bottomWrapper.scrollLeft !== topWrapper.scrollLeft) {
                    bottomWrapper.scrollLeft = topWrapper.scrollLeft;
                }
            });
            bottomWrapper.addEventListener('scroll', () => {
                if (topWrapper.scrollLeft !== bottomWrapper.scrollLeft) {
                    topWrapper.scrollLeft = bottomWrapper.scrollLeft;
                }
            });
        }
    },

    renderHeader(info) {
        if (!info) return;
        document.getElementById('rm-company-name').innerText = info.company_name || 'PT Otsuka Indonesia';
        document.getElementById('rm-name').innerText = info.rm_name || '-';
        document.getElementById('rm-region-name').innerText = info.region_name || '-';
        document.getElementById('rm-region-code').innerText = info.region_code || '-';

        const areasList = document.getElementById('rm-areas-list');
        areasList.innerHTML = '';
        if (info.areas && info.areas.length) {
            info.areas.forEach(area => {
                const badge = document.createElement('span');
                badge.className = 'rm-area-badge';
                badge.innerText = area;
                areasList.appendChild(badge);
            });
        } else {
            areasList.innerHTML = '<span class="text-muted">-</span>';
        }
    },

    renderTableHeaders() {
        const thead = document.getElementById('rm-table-thead');
        
        // Row 1: PRODUCT, UNIT TOTAL, each Area
        let r1 = `
            <tr>
                <th rowspan="2" class="align-middle rm-col-product">PRODUCT</th>
                <th colspan="3" class="bg-warning text-dark font-weight-bold rm-col-unit-total">UNIT TOTAL</th>
                <th rowspan="2" class="align-middle bg-warning text-dark font-weight-bold rm-col-tot-val">VALUE</th>
        `;

        // Row 2: Months under UNIT TOTAL, and Sub-headers for Areas
        let r2 = `
            <tr>
                <th class="bg-warning text-dark rm-col-tot-m1">${this.periodColumns.month1_label || 'Month 1'}</th>
                <th class="bg-warning text-dark rm-col-tot-m2">${this.periodColumns.month2_label || 'Month 2'}</th>
                <th class="bg-warning text-dark rm-col-tot-m3">${this.periodColumns.month3_label || 'Month 3'}</th>
        `;

        this.areas.forEach(area => {
            const initial = area.name.substring(0, 3).toUpperCase();
            r1 += `
                <th colspan="6" class="area-header-block bg-info text-white">
                    <div>${area.name}</div>
                    <div class="mt-1">
                        <span class="badge badge-light area-status-badge">${area.status_label}</span>
                    </div>
                    ${this.renderAreaActions(area)}
                </th>
            `;

            r2 += `
                <th class="area-data-cell">Avg Unit</th>
                <th class="area-data-cell">Target</th>
                <th class="area-data-cell bg-light">${this.periodColumns.month1_label || 'Month 1'}</th>
                <th class="area-data-cell bg-light">${this.periodColumns.month2_label || 'Month 2'}</th>
                <th class="area-data-cell bg-light">${this.periodColumns.month3_label || 'Month 3'}</th>
                <th class="area-data-cell">Value</th>
            `;
        });

        r1 += `</tr>`;
        r2 += `</tr>`;

        thead.innerHTML = r1 + r2;
    },

    renderAreaActions(area) {
        if (area.status === 'review') {
            return `
                <div class="area-actions btn-group">
                    <button class="btn btn-xs btn-success py-0 px-2" onclick="BestEstimateRM.approveArea(${area.header_id})">Approve</button>
                    <button class="btn btn-xs btn-danger py-0 px-2" onclick="BestEstimateRM.rejectArea(${area.header_id})">Reject</button>
                </div>
            `;
        }
        return '';
    },

    formatNumber(num) {
        return new Intl.NumberFormat('en-US', {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2
        }).format(num);
    },

    renderTableBody() {
        const tbody = document.getElementById('rm-table-tbody');
        tbody.innerHTML = '';

        if (!this.grid.length) {
            tbody.innerHTML = `<tr><td colspan="100" class="text-center py-4 text-muted">No product data available.</td></tr>`;
            return;
        }

        let currentSubgroupId = null;
        let currentSubgroupLabel = null;
        let subgroupTotals = null;

        const createEmptyTotals = () => {
            const tot = {
                total_regional: { avg_unit: 0, target_unit: 0, month1_unit: 0, month2_unit: 0, month3_unit: 0, value: 0 },
                areas: {}
            };
            this.areas.forEach(a => {
                tot.areas[a.id] = { avg_unit: 0, target_unit: 0, month1_unit: 0, month2_unit: 0, month3_unit: 0, value: 0 };
            });
            return tot;
        };

        const grandTotals = createEmptyTotals();

        const renderTotalRow = (label, totals, isGrand = false) => {
            const tr = document.createElement('tr');
            tr.className = isGrand ? 'grand-total-row' : 'subgroup-row';
            
            let html = `
                <td class="rm-col-product">${isGrand ? label : 'TOTAL ' + label.toUpperCase()}</td>
                <td class="text-right rm-col-tot-m1">${this.formatNumber(totals.total_regional.month1_unit)}</td>
                <td class="text-right rm-col-tot-m2">${this.formatNumber(totals.total_regional.month2_unit)}</td>
                <td class="text-right rm-col-tot-m3">${this.formatNumber(totals.total_regional.month3_unit)}</td>
                <td class="text-right rm-col-tot-val">${this.formatNumber(totals.total_regional.value)}</td>
            `;

            this.areas.forEach(a => {
                const at = totals.areas[a.id];
                html += `
                    <td class="text-right">${this.formatNumber(at.avg_unit)}</td>
                    <td class="text-right">${this.formatNumber(at.target_unit)}</td>
                    <td class="text-right font-weight-bold">${this.formatNumber(at.month1_unit)}</td>
                    <td class="text-right font-weight-bold">${this.formatNumber(at.month2_unit)}</td>
                    <td class="text-right font-weight-bold">${this.formatNumber(at.month3_unit)}</td>
                    <td class="text-right font-weight-bold">${this.formatNumber(at.value)}</td>
                `;
            });

            tr.innerHTML = html;
            tbody.appendChild(tr);
        };

        this.grid.forEach(row => {
            const subgroupId = row.subgroup_id || `ungrouped-${row.subgroup_name}`;
            if (subgroupId !== currentSubgroupId) {
                if (currentSubgroupId !== null) {
                    renderTotalRow(currentSubgroupLabel, subgroupTotals);
                }
                currentSubgroupId = subgroupId;
                currentSubgroupLabel = row.subgroup_name;
                subgroupTotals = createEmptyTotals();
            }

            // Draw product row
            const tr = document.createElement('tr');
            let rHtml = `
                <td class="rm-col-product">${row.product_name}</td>
                <td class="text-right font-weight-bold total-regional-cell rm-col-tot-m1" id="total-month1-${row.product_id}">${this.formatNumber(row.total_regional.month1_unit)}</td>
                <td class="text-right font-weight-bold total-regional-cell rm-col-tot-m2" id="total-month2-${row.product_id}">${this.formatNumber(row.total_regional.month2_unit)}</td>
                <td class="text-right font-weight-bold total-regional-cell rm-col-tot-m3" id="total-month3-${row.product_id}">${this.formatNumber(row.total_regional.month3_unit)}</td>
                <td class="text-right font-weight-bold total-regional-cell rm-col-tot-val" id="total-val-${row.product_id}">${this.formatNumber(row.total_regional.value)}</td>
            `;

            // Accumulate to totals
            subgroupTotals.total_regional.month1_unit += row.total_regional.month1_unit;
            subgroupTotals.total_regional.month2_unit += row.total_regional.month2_unit;
            subgroupTotals.total_regional.month3_unit += row.total_regional.month3_unit;
            subgroupTotals.total_regional.value += row.total_regional.value;

            grandTotals.total_regional.month1_unit += row.total_regional.month1_unit;
            grandTotals.total_regional.month2_unit += row.total_regional.month2_unit;
            grandTotals.total_regional.month3_unit += row.total_regional.month3_unit;
            grandTotals.total_regional.value += row.total_regional.value;

            this.areas.forEach(a => {
                const ad = row.areas[a.id] || { avg_unit: 0, target_unit: 0, month1_unit: 0, month2_unit: 0, month3_unit: 0, value: 0, editable: false };
                
                let month1Cell = `<td>${this.formatNumber(ad.month1_unit)}</td>`;
                let month2Cell = `<td>${this.formatNumber(ad.month2_unit)}</td>`;
                let month3Cell = `<td>${this.formatNumber(ad.month3_unit)}</td>`;

                if (ad.editable && ad.detail_id) {
                    month1Cell = `
                        <td class="input-cell">
                            <input type="number" step="any" class="be-rm-input" 
                                   data-detail-id="${ad.detail_id}" 
                                   data-header-id="${a.header_id}" 
                                   data-product-id="${row.product_id}"
                                   data-field="be_month1_unit" 
                                   value="${ad.month1_unit}">
                        </td>
                    `;
                    month2Cell = `
                        <td class="input-cell">
                            <input type="number" step="any" class="be-rm-input" 
                                   data-detail-id="${ad.detail_id}" 
                                   data-header-id="${a.header_id}" 
                                   data-product-id="${row.product_id}"
                                   data-field="be_month2_unit" 
                                   value="${ad.month2_unit}">
                        </td>
                    `;
                    month3Cell = `
                        <td class="input-cell">
                            <input type="number" step="any" class="be-rm-input" 
                                   data-detail-id="${ad.detail_id}" 
                                   data-header-id="${a.header_id}" 
                                   data-product-id="${row.product_id}"
                                   data-field="be_month3_unit" 
                                   value="${ad.month3_unit}">
                        </td>
                    `;
                }

                rHtml += `
                    <td class="text-right">${this.formatNumber(ad.avg_unit)}</td>
                    <td class="text-right">${this.formatNumber(ad.target_unit)}</td>
                    ${month1Cell}
                    ${month2Cell}
                    ${month3Cell}
                    <td class="text-right font-weight-bold" id="val-${a.id}-${row.product_id}">${this.formatNumber(ad.value)}</td>
                `;

                subgroupTotals.areas[a.id].avg_unit += ad.avg_unit;
                subgroupTotals.areas[a.id].target_unit += ad.target_unit;
                subgroupTotals.areas[a.id].month1_unit += ad.month1_unit;
                subgroupTotals.areas[a.id].month2_unit += ad.month2_unit;
                subgroupTotals.areas[a.id].month3_unit += ad.month3_unit;
                subgroupTotals.areas[a.id].value += ad.value;

                grandTotals.areas[a.id].avg_unit += ad.avg_unit;
                grandTotals.areas[a.id].target_unit += ad.target_unit;
                grandTotals.areas[a.id].month1_unit += ad.month1_unit;
                grandTotals.areas[a.id].month2_unit += ad.month2_unit;
                grandTotals.areas[a.id].month3_unit += ad.month3_unit;
                grandTotals.areas[a.id].value += ad.value;
            });

            tr.innerHTML = rHtml;
            tbody.appendChild(tr);
        });

        // Write last subgroup
        if (currentSubgroupId !== null) {
            renderTotalRow(currentSubgroupLabel, subgroupTotals);
        }

        // Write grand totals
        renderTotalRow('TOTAL REGIONAL', grandTotals, true);
    },

    handleInput(input) {
        const headerId = input.dataset.headerId;
        const detailId = input.dataset.detailId;
        const field = input.dataset.field;
        const val = parseFloat(input.value) || 0;

        if (!headerId || !detailId) return;

        // Save local edits
        if (!this.pendingEdits[headerId]) {
            this.pendingEdits[headerId] = {};
        }
        if (!this.pendingEdits[headerId][detailId]) {
            this.pendingEdits[headerId][detailId] = { id: detailId };
        }
        this.pendingEdits[headerId][detailId][field] = val;

        // Calculate and update UI values immediately (Month 1/2/3 and Value)
        this.recalculateRow(input);

        // Debounce auto-save per Header ID
        if (this.autoSaveTimers[headerId]) {
            clearTimeout(this.autoSaveTimers[headerId]);
        }
        this.autoSaveTimers[headerId] = setTimeout(() => {
            this.saveHeader(headerId);
        }, 1000);
    },

    recalculateRow(input) {
        const productId = input.dataset.productId;
        const headerId = input.dataset.headerId;

        // Find all inputs for this detail row
        const rowInputs = document.querySelectorAll(`[data-product-id="${productId}"][data-header-id="${headerId}"]`);
        let m1 = 0, m2 = 0, m3 = 0;
        rowInputs.forEach(inp => {
            const v = parseFloat(inp.value) || 0;
            if (inp.dataset.field === 'be_month1_unit') m1 = v;
            if (inp.dataset.field === 'be_month2_unit') m2 = v;
            if (inp.dataset.field === 'be_month3_unit') m3 = v;
        });

        // Get HJP to calculate value
        // HJP = value / month1_unit from the original cell, or we can just fetch it.
        // Actually, we can get actual HJP value if we calculate value = target_hjp * month1_unit
        // Let's find the original product row from grid payload
        const productRow = this.grid.find(p => String(p.product_id) === String(productId));
        if (productRow) {
            const areaId = this.areas.find(a => String(a.header_id) === String(headerId))?.id;
            if (areaId) {
                // Find target HJP (which equals global HJP)
                // Let's get it by dividing original value by original month1_unit, or keep it from database
                const originalArea = productRow.areas[areaId];
                const hjp = originalArea && originalArea.month1_unit !== 0 ? originalArea.value / originalArea.month1_unit : 0;
                const newVal = hjp * m1;
                
                // Update specific area value cell
                const valCell = document.getElementById(`val-${areaId}-${productId}`);
                if (valCell) {
                    valCell.innerText = this.formatNumber(newVal);
                }

                // Recalculate and update the product's Total Regional row cells
                let totalM1 = 0, totalM2 = 0, totalM3 = 0, totalVal = 0;
                this.areas.forEach(a => {
                    if (String(a.header_id) === String(headerId)) {
                        totalM1 += m1;
                        totalM2 += m2;
                        totalM3 += m3;
                        totalVal += newVal;
                    } else {
                        const areaProdData = productRow.areas[a.id];
                        if (areaProdData) {
                            totalM1 += areaProdData.month1_unit;
                            totalM2 += areaProdData.month2_unit;
                            totalM3 += areaProdData.month3_unit;
                            totalVal += areaProdData.value;
                        }
                    }
                });

                const totalM1Cell = document.getElementById(`total-month1-${productId}`);
                if (totalM1Cell) totalM1Cell.innerText = this.formatNumber(totalM1);
                
                const totalM2Cell = document.getElementById(`total-month2-${productId}`);
                if (totalM2Cell) totalM2Cell.innerText = this.formatNumber(totalM2);
                
                const totalM3Cell = document.getElementById(`total-month3-${productId}`);
                if (totalM3Cell) totalM3Cell.innerText = this.formatNumber(totalM3);

                const totalValCell = document.getElementById(`total-val-${productId}`);
                if (totalValCell) totalValCell.innerText = this.formatNumber(totalVal);
            }
        }
    },

    async saveHeader(headerId) {
        const edits = this.pendingEdits[headerId];
        if (!edits || !Object.keys(edits).length) return;

        // Clear edits
        this.pendingEdits[headerId] = {};

        const detailsData = Object.values(edits);
        const url = this.urls.saveDraftTemplate.replace('/0/', `/${headerId}/`);

        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCookie('csrftoken')
                },
                body: JSON.stringify({ details: detailsData })
            });
            const data = await res.json();
            if (data.status === 'success') {
                toastr.success('Perubahan otomatis disimpan.');
            } else {
                toastr.error(data.message || 'Gagal menyimpan perubahan.');
            }
        } catch (err) {
            toastr.error('Kesalahan koneksi saat menyimpan.');
            console.error(err);
        }
    },

    async approveArea(headerId) {
        if (!confirm('Apakah Anda yakin ingin menyetujui Best Estimate ini?')) return;
        const url = this.urls.approveTemplate.replace('/0/', `/${headerId}/`);
        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCookie('csrftoken')
                }
            });
            const data = await res.json();
            if (data.status === 'success') {
                toastr.success(data.message);
                this.loadDashboard();
            } else {
                toastr.error(data.message);
            }
        } catch (err) {
            toastr.error('Gagal memproses approval.');
        }
    },

    async rejectArea(headerId) {
        if (!confirm('Apakah Anda yakin ingin menolak (reject) Best Estimate ini?')) return;
        const url = this.urls.rejectTemplate.replace('/0/', `/${headerId}/`);
        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCookie('csrftoken')
                }
            });
            const data = await res.json();
            if (data.status === 'success') {
                toastr.success(data.message);
                this.loadDashboard();
            } else {
                toastr.error(data.message);
            }
        } catch (err) {
            toastr.error('Gagal memproses penolakan.');
        }
    },

    getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
};

document.addEventListener('DOMContentLoaded', () => {
    BestEstimateRM.init();
});
