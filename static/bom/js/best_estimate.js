const BestEstimate = {
    headerId: null,
    status: 'draft',
    userRole: null,
    translations: {},
    urls: {},
    activePeriod: null,
    previewTimer: null,
    autoSaveTimer: null,
    autoSaveRequest: null,
    autoSavePromise: null,
    hasPendingChanges: false,
    permissions: {
        canCreate: false,
        canView: false,
        canEdit: false,
        canSubmit: false,
        canApprove: false,
        canReject: false,
    },

    init() {
        const container = document.querySelector('.best-estimate-page');
        if (!container) return;

        this.headerId = container.dataset.id || null;
        this.status = container.dataset.status || 'draft';
        this.userRole = container.dataset.userRole || null;

        this.urls = {
            worksheet: container.dataset.urlWorksheet,
            preview: container.dataset.urlPreview,
            saveTemplate: container.dataset.urlSaveTemplate,
            submitTemplate: container.dataset.urlSubmitTemplate,
            approveTemplate: container.dataset.urlApproveTemplate,
            rejectTemplate: container.dataset.urlRejectTemplate,
        };

        // Load translations from data attributes
        this.translations = {
            confirmTitle: container.dataset.confirmTitle || 'Konfirmasi',
            confirmSubmit: container.dataset.confirmSubmit || 'Kirim ke Review?',
            confirmApprove: container.dataset.confirmApprove || 'Tandai sebagai Selesai?',
            confirmReject: container.dataset.confirmReject || 'Tolak?',
            btnYes: container.dataset.btnYes || 'Ya',
            btnCancel: container.dataset.btnCancel || 'Batal',
            successSave: container.dataset.successSave || 'Tersimpan.',
            successSubmit: container.dataset.successSubmit || 'Berhasil dikirim ke Review.',
            successApprove: container.dataset.successApprove || 'Berhasil diselesaikan.',
            successReject: container.dataset.successReject || 'Ditolak.',
        };

        // Bind toolbar button handlers
        const btnSave = document.getElementById('be-btn-save');
        if (btnSave) btnSave.addEventListener('click', () => this.save());

        const btnSubmit = document.getElementById('be-btn-submit');
        if (btnSubmit) btnSubmit.addEventListener('click', () => this.submit());

        const btnApprove = document.getElementById('be-btn-approve');
        if (btnApprove) btnApprove.addEventListener('click', () => this.approve());

        const btnReject = document.getElementById('be-btn-reject');
        if (btnReject) btnReject.addEventListener('click', () => this.reject());

        const periodFilter = document.getElementById('be-period-filter');
        if (periodFilter) {
            this.activePeriod = periodFilter.value;
            this.initMonthPicker();

            periodFilter.addEventListener('change', async () => {
                await this.flushPendingChanges();
                this.activePeriod = periodFilter.value;

                // Reset headerId saat ganti periode agar mencari header baru untuk periode ini
                this.headerId = null;

                const headerFilter = document.getElementById('be-header-filter');
                if (headerFilter) {
                    headerFilter.value = '';
                    if (window.jQuery && $.fn.select2 && $(headerFilter).hasClass('select2-hidden-accessible')) {
                        $(headerFilter).val('').trigger('change.select2');
                    }
                }

                this.loadWorksheet();
            });
        }

        const headerFilter = document.getElementById('be-header-filter');
        if (headerFilter) {
            if (window.jQuery) {
                $(headerFilter).on('change', async (e) => {
                    const newVal = e.target.value || null;
                    if (newVal && newVal !== this.headerId) {
                        await this.flushPendingChanges();
                        this.headerId = newVal;
                        this.loadWorksheet();
                    }
                });
            } else {
                headerFilter.addEventListener('change', async () => {
                    const newVal = headerFilter.value || null;
                    if (newVal && newVal !== this.headerId) {
                        await this.flushPendingChanges();
                        this.headerId = newVal;
                        this.loadWorksheet();
                    }
                });
            }
        }

        const tableEl = document.querySelector('.be-table');
        if (tableEl) {
            tableEl.addEventListener('input', (e) => {
                if (e.target.classList.contains('be-input')) {
                    this.hasPendingChanges = true;
                    this.scheduleAutoSave();
                }
            });

            tableEl.addEventListener('blur', (e) => {
                if (e.target.classList.contains('be-input')) {
                    this.flushPendingChanges();
                }
            }, true);
        }

        this.loadWorksheet();
    },

    initMonthPicker() {
        const input = document.getElementById('be-period-filter');
        const trigger = document.getElementById('be-period-picker-trigger');
        const popover = document.getElementById('be-month-popover');
        const yearLabel = document.getElementById('be-year-label');
        const prevBtn = document.getElementById('be-year-prev');
        const nextBtn = document.getElementById('be-year-next');
        const monthGrid = document.getElementById('be-month-grid');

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

    scheduleAutoSave() {
        if (!this.headerId || !this.permissions.canEdit) {
            return;
        }

        window.clearTimeout(this.previewTimer);
        window.clearTimeout(this.autoSaveTimer);
        this.autoSaveTimer = window.setTimeout(() => this.save({ silent: true }), 500);
    },

    async flushPendingChanges() {
        if (!this.headerId || !this.permissions.canEdit) {
            return;
        }

        window.clearTimeout(this.autoSaveTimer);

        if (this.autoSavePromise) {
            await this.autoSavePromise;
            return;
        }

        if (this.hasPendingChanges) {
            await this.save({ silent: true });
        }
    },

    buildActionUrl(template, headerId) {
        return template.replace('/0/', `/${headerId}/`);
    },

    showLoading(show = true) {
        const overlay = document.querySelector('.be-overlay');
        if (overlay) {
            overlay.style.display = show ? 'flex' : 'none';
        }
    },

    formatNumber(num) {
        return new Intl.NumberFormat('en-US', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(num);
    },

    parseNumber(val) {
        const parsed = parseFloat(val);
        return isNaN(parsed) ? 0 : parsed;
    },

    formatPeriodColumnLabel(periodValue) {
        if (!periodValue) {
            return '-';
        }

        const [year, month] = String(periodValue).split('-').map(Number);
        if (!year || !month) {
            return periodValue;
        }

        return new Intl.DateTimeFormat('en-US', {
            month: 'short',
            year: 'numeric',
        }).format(new Date(year, month - 1, 1));
    },

    renderPeriodColumns(periodColumns) {
        const labels = periodColumns || {};
        const mapping = {
            'be-col-month1': labels.month1_label || this.formatPeriodColumnLabel(this.activePeriod),
            'be-col-month2': labels.month2_label || '-',
            'be-col-month3': labels.month3_label || '-',
        };

        Object.entries(mapping).forEach(([id, value]) => {
            const element = document.getElementById(id);
            if (element) {
                element.innerText = value;
            }
        });
    },

    loadWorksheet() {
        this.showLoading(true);
        const params = new URLSearchParams();
        if (this.activePeriod) {
            params.set('period', this.activePeriod);
        }
        if (this.headerId) {
            params.set('header_id', this.headerId);
        }

        const url = `${this.urls.worksheet}?${params.toString()}`;

        fetch(url)
            .then(res => {
                if (!res.ok) throw new Error('Failed to load worksheet.');
                return res.json();
            })
            .then(data => {
                if (data.status === 'success') {
                    this.headerId = data.header ? data.header.id : null;
                    this.status = data.header ? (data.header.status || 'draft') : 'draft';
                    this.activePeriod = data.period || this.activePeriod;
                    this.permissions = this.normalizePermissions(data.permissions);
                    this.userRole = data.permissions ? (data.permissions.user_role || this.userRole) : this.userRole;
                    this.renderHeaderOptions(data.header_options || []);
                    this.renderWorksheet(data);
                } else {
                    toastr.error(data.message);
                }
            })
            .catch(err => {
                toastr.error(err.message);
            })
            .finally(() => {
                this.showLoading(false);
            });
    },

    normalizePermissions(permissions) {
        return {
            canCreate: !!permissions?.can_create,
            canView: !!permissions?.can_view,
            canEdit: !!permissions?.can_edit,
            canSubmit: !!permissions?.can_submit,
            canApprove: !!permissions?.can_approve,
            canReject: !!permissions?.can_reject,
        };
    },

    renderHeaderOptions(options) {
        const wrapper = document.getElementById('be-header-filter-wrap');
        const select = document.getElementById('be-header-filter');
        if (!wrapper || !select) {
            return;
        }

        // Safely destroy existing Select2 instance if present before updating options
        if (window.jQuery && $.fn.select2 && $(select).hasClass('select2-hidden-accessible')) {
            $(select).select2('destroy');
        }

        select.innerHTML = '<option value="">- Search / Select Worksheet -</option>';
        options.forEach((option) => {
            const el = document.createElement('option');
            el.value = option.id;
            el.textContent = option.label;
            if (String(option.id) === String(this.headerId)) {
                el.selected = true;
            }
            select.appendChild(el);
        });

        const shouldShow = options.length > 1;
        wrapper.style.display = shouldShow ? 'block' : 'none';

        if (shouldShow && window.jQuery && $.fn.select2) {
            $(select).select2({
                theme: 'bootstrap4',
                width: '100%',
                placeholder: '- Search / Select Worksheet -',
                allowClear: false
            });
        }
    },

    renderWorksheet(data) {
        const periodFilter = document.getElementById('be-period-filter');
        if (periodFilter && data.period) {
            periodFilter.value = data.period;
        }

        this.renderPeriodColumns(data.period_columns);

        this.renderHeader(data.header);
        this.renderActions(data.header, this.permissions);

        const tbody = document.getElementById('be-details-tbody');
        tbody.innerHTML = '';

        if (!data.header || !data.details || !data.details.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="15" class="text-center text-muted py-4">${data.empty_state || 'No worksheet data available.'}</td>
                </tr>
            `;
            this.resetSummary();
            return;
        }

        let currentSubgroupId = null;
        let currentSubgroupLabel = null;
        let subgroupTotals = null;

        const createEmptySubgroupTotals = () => ({
            avgUnit: 0,
            avgValue: 0,
            targetUnit: 0,
            targetValue: 0,
            beMonth1Unit: 0,
            beMonth2Unit: 0,
            beMonth3Unit: 0,
            beValue: 0,
        });

        const renderSubgroupTotalRow = (label, totals) => {
            if (!label || !totals) {
                return;
            }

            const achievement = totals.targetValue === 0 ? 0 : (totals.beValue / totals.targetValue) * 100;
            const growth = totals.avgValue === 0 ? 0 : ((totals.beValue - totals.avgValue) / totals.avgValue) * 100;
            const achievementUnit = totals.targetUnit === 0 ? 0 : (totals.beMonth1Unit / totals.targetUnit) * 100;
            const growthUnit = totals.avgUnit === 0 ? 0 : ((totals.beMonth1Unit - totals.avgUnit) / totals.avgUnit) * 100;

            const totalRow = document.createElement('tr');
            totalRow.className = 'be-subgroup-total-row';
            totalRow.innerHTML = `
                <td>TOTAL ${label}</td>
                <td>-</td>
                <td>${this.formatNumber(totals.avgUnit)}</td>
                <td>${this.formatNumber(totals.avgValue)}</td>
                <td>-</td>
                <td>${this.formatNumber(totals.targetUnit)}</td>
                <td>${this.formatNumber(totals.targetValue)}</td>
                <td>${this.formatNumber(totals.beMonth1Unit)}</td>
                <td>${this.formatNumber(totals.beMonth2Unit)}</td>
                <td>${this.formatNumber(totals.beMonth3Unit)}</td>
                <td>${this.formatNumber(totals.beValue)}</td>
                <td class="text-center"><span class="be-badge ${this.getBadgeClass(achievementUnit)}">${this.formatNumber(achievementUnit)}%</span></td>
                <td class="text-center"><span class="be-badge ${this.getBadgeClass(achievement)}">${this.formatNumber(achievement)}%</span></td>
                <td class="text-center"><span class="be-badge ${this.getBadgeClass(growthUnit)}">${this.formatNumber(growthUnit)}%</span></td>
                <td class="text-center"><span class="be-badge ${this.getBadgeClass(growth)}">${this.formatNumber(growth)}%</span></td>
            `;
            tbody.appendChild(totalRow);
        };

        data.details.forEach(item => {
            const subgroupId = item.product_subgroup_id || `ungrouped-${item.product_subgroup}`;
            if (subgroupId !== currentSubgroupId) {
                if (currentSubgroupId !== null) {
                    renderSubgroupTotalRow(currentSubgroupLabel, subgroupTotals);
                }

                currentSubgroupId = subgroupId;
                currentSubgroupLabel = item.product_subgroup || 'Ungrouped Product';
                subgroupTotals = createEmptySubgroupTotals();
            }

            subgroupTotals.avgUnit += this.parseNumber(item.avg_unit);
            subgroupTotals.avgValue += this.parseNumber(item.avg_value);
            subgroupTotals.targetUnit += this.parseNumber(item.target_unit);
            subgroupTotals.targetValue += this.parseNumber(item.target_value);
            subgroupTotals.beMonth1Unit += this.parseNumber(item.be_month1_unit);
            subgroupTotals.beValue += this.parseNumber(item.be_value);
            subgroupTotals.beMonth2Unit += this.parseNumber(item.be_month2_unit);
            subgroupTotals.beMonth3Unit += this.parseNumber(item.be_month3_unit);

            const tr = document.createElement('tr');
            if (item.id !== null && item.id !== undefined && item.id !== '') {
                tr.dataset.id = item.id;
            }
            if (item.product_id !== null && item.product_id !== undefined && item.product_id !== '') {
                tr.dataset.productId = item.product_id;
            }
            const isEditable = !!item.editable;
            tr.innerHTML = `
                <td class="be-cell-product">
                    <span class="be-product-name">${item.product_name}</span>
                    <span class="be-product-meta">${item.product_code} · ${item.product_subgroup}</span>
                </td>
                <td><span class="be-readonly-val">${this.formatNumber(item.avg_hjp)}</span></td>
                <td><span class="be-readonly-val" data-field="avg_unit">${this.formatNumber(item.avg_unit)}</span></td>
                <td class="text-right font-weight-bold be-val-avg_value">${this.formatNumber(item.avg_value)}</td>
                <td><span class="be-readonly-val">${this.formatNumber(item.target_hjp)}</span></td>
                <td><span class="be-readonly-val" data-field="target_unit">${this.formatNumber(item.target_unit)}</span></td>
                <td class="text-right font-weight-bold be-val-target_value">${this.formatNumber(item.target_value)}</td>
                <td>
                    <input type="number" step="0.01" class="form-control form-control-sm be-input text-right"
                           data-field="be_month1_unit" value="${item.be_month1_unit}" ${isEditable ? '' : 'disabled'}>
                </td>
                <td>
                    <input type="number" step="0.01" class="form-control form-control-sm be-input text-right"
                           data-field="be_month2_unit" value="${item.be_month2_unit}" ${isEditable ? '' : 'disabled'}>
                </td>
                <td>
                    <input type="number" step="0.01" class="form-control form-control-sm be-input text-right"
                           data-field="be_month3_unit" value="${item.be_month3_unit}" ${isEditable ? '' : 'disabled'}>
                </td>
                <td class="text-right font-weight-bold be-val-be_value">${this.formatNumber(item.be_value)}</td>
                <td class="text-center font-weight-bold be-val-achievement">
                    <span class="be-badge ${this.getBadgeClass(item.achievement_unit)}">${this.formatNumber(item.achievement_unit)}%</span>
                </td>
                <td class="text-center font-weight-bold be-val-achievement">
                    <span class="be-badge ${this.getBadgeClass(item.achievement_value ?? item.achievement)}">${this.formatNumber(item.achievement_value ?? item.achievement)}%</span>
                </td>
                <td class="text-center font-weight-bold be-val-growth">
                    <span class="be-badge ${this.getBadgeClass(item.growth_unit)}">${this.formatNumber(item.growth_unit)}%</span>
                </td>
                <td class="text-center font-weight-bold be-val-growth">
                    <span class="be-badge ${this.getBadgeClass(item.growth_value ?? item.growth)}">${this.formatNumber(item.growth_value ?? item.growth)}%</span>
                </td>
            `;
            tbody.appendChild(tr);
        });

        if (currentSubgroupId !== null) {
            renderSubgroupTotalRow(currentSubgroupLabel, subgroupTotals);
        }

        this.renderSummary(data.summary);
    },

    getBadgeClass(val) {
        if (val > 0) return 'be-badge-positive';
        if (val < 0) return 'be-badge-negative';
        return 'be-badge-neutral';
    },

    renderHeader(header) {
        if (!header) {
            header = {
                company_name: 'PT Otsuka Indonesia',
                period_label: this.activePeriod || '-',
                am_name: '-',
                branch_name: '-',
                am_area: '-',
                rm_name: '-',
                region_name: '-',
                rm_area: '-',
                employee_code: '-',
                status_label: '-',
                status: 'draft',
            };
        }

        const mapping = {
            'be-company-name': header.company_name,
            'be-page-title': `BEST ESTIMATE (${header.period_label})`,
            'be-am-name': header.am_name,
            'be-branch-name': header.branch_name,
            'be-am-area': header.am_area,
            'be-rm-name': header.rm_name,
            'be-region-name': header.region_name,
            'be-rm-area': header.rm_area,
            'be-period-label': header.period_label,
            'be-employee-code': header.employee_code,
            'be-status-label': header.status_label,
        };

        Object.entries(mapping).forEach(([id, value]) => {
            const element = document.getElementById(id);
            if (element) {
                element.innerText = value || '-';
            }
        });

        const statusElement = document.getElementById('be-status-label');
        if (statusElement) {
            const statusClass = {
                draft: 'badge-secondary',
                review: 'badge-warning',
                selesai: 'badge-success',
            }[header.status] || 'badge-secondary';
            statusElement.className = `badge ${statusClass} p-2`;
        }

        // Update local status
        if (header.status) {
            this.status = header.status;
        }
    },

    renderActions(header, permissions) {
        const show = (id, visible) => {
            const element = document.getElementById(id);
            if (element) {
                element.style.display = visible ? 'inline-flex' : 'none';
            }
        };

        const hasHeader = !!header && !!header.id;
        const status = this.status || 'draft';
        const role = this.userRole || permissions?.user_role;

        // Tombol Save (hidden by default, auto-save handle ini)
        show('be-btn-save', false);

        // AM: "Kirim ke Review" muncul saat status DRAFT dan canSubmit
        // RM: "Selesai" muncul saat status REVIEW dan canApprove
        // RM: "Reject" muncul saat status REVIEW dan canReject
        // Keduanya hanya muncul jika ada header
        show('be-btn-submit', hasHeader && permissions.canSubmit && status === 'draft');
        show('be-btn-approve', hasHeader && permissions.canApprove && status === 'review');
        show('be-btn-reject', hasHeader && permissions.canReject && status === 'review');
    },

    renderSummary(summary) {
        if (!summary) {
            this.resetSummary();
            return;
        }

        document.getElementById('be-total-avg-unit').innerText = this.formatNumber(summary.total_avg_unit);
        document.getElementById('be-total-avg-val').innerText = this.formatNumber(summary.total_avg_value);
        document.getElementById('be-total-target-unit').innerText = this.formatNumber(summary.total_target_unit);
        document.getElementById('be-total-target-val').innerText = this.formatNumber(summary.total_target_value);
        document.getElementById('be-total-be1-unit').innerText = this.formatNumber(summary.total_be_month1_unit);
        document.getElementById('be-total-be2-unit').innerText = this.formatNumber(summary.total_be_month2_unit);
        document.getElementById('be-total-be3-unit').innerText = this.formatNumber(summary.total_be_month3_unit);
        document.getElementById('be-total-be-val').innerText = this.formatNumber(summary.total_be_value);

        const totalAchUnit = summary.overall_achievement_unit ?? 0;
        const totalAchValue = summary.overall_achievement_value ?? summary.overall_achievement ?? 0;
        const totalGrowthUnit = summary.overall_growth_unit ?? 0;
        const totalGrowthValue = summary.overall_growth_value ?? summary.overall_growth ?? 0;

        const totalAchUnitSpan = document.querySelector('#be-total-achievement-unit span');
        if (totalAchUnitSpan) {
            totalAchUnitSpan.innerText = this.formatNumber(totalAchUnit) + '%';
            totalAchUnitSpan.className = `be-badge ${this.getBadgeClass(totalAchUnit)}`;
        }

        const totalAchValueSpan = document.querySelector('#be-total-achievement-value span');
        if (totalAchValueSpan) {
            totalAchValueSpan.innerText = this.formatNumber(totalAchValue) + '%';
            totalAchValueSpan.className = `be-badge ${this.getBadgeClass(totalAchValue)}`;
        }

        const totalGrowthUnitSpan = document.querySelector('#be-total-growth-unit span');
        if (totalGrowthUnitSpan) {
            totalGrowthUnitSpan.innerText = this.formatNumber(totalGrowthUnit) + '%';
            totalGrowthUnitSpan.className = `be-badge ${this.getBadgeClass(totalGrowthUnit)}`;
        }

        const totalGrowthValueSpan = document.querySelector('#be-total-growth-value span');
        if (totalGrowthValueSpan) {
            totalGrowthValueSpan.innerText = this.formatNumber(totalGrowthValue) + '%';
            totalGrowthValueSpan.className = `be-badge ${this.getBadgeClass(totalGrowthValue)}`;
        }

        const cardAvgVal = document.getElementById('be-card-avg-val');
        if (cardAvgVal) cardAvgVal.innerText = this.formatNumber(summary.total_avg_value);

        const cardTargetVal = document.getElementById('be-card-target-val');
        if (cardTargetVal) cardTargetVal.innerText = this.formatNumber(summary.total_target_value);

        const cardBeVal = document.getElementById('be-card-be-val');
        if (cardBeVal) cardBeVal.innerText = this.formatNumber(summary.total_be_value);

        const cardAch = document.getElementById('be-card-achievement');
        if (cardAch) {
            cardAch.innerText = this.formatNumber(totalAchValue) + '%';
            cardAch.className = `be-summary-val be-badge ${this.getBadgeClass(totalAchValue)}`;
        }

        const cardGrowth = document.getElementById('be-card-growth');
        if (cardGrowth) {
            cardGrowth.innerText = this.formatNumber(totalGrowthValue) + '%';
            cardGrowth.className = `be-summary-val be-badge ${this.getBadgeClass(totalGrowthValue)}`;
        }
    },

    resetSummary() {
        this.renderSummary({
            total_avg_unit: 0,
            total_avg_value: 0,
            total_target_unit: 0,
            total_target_value: 0,
            total_be_month1_unit: 0,
            total_be_month2_unit: 0,
            total_be_month3_unit: 0,
            total_be_value: 0,
            overall_achievement_unit: 0,
            overall_achievement_value: 0,
            overall_growth_unit: 0,
            overall_growth_value: 0,
            overall_achievement: 0,
            overall_growth: 0,
        });
    },

    preview() {
        if (!this.headerId) {
            return;
        }

        fetch(this.urls.preview, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken
            },
            body: JSON.stringify({
                header_id: this.headerId,
                details: this.getDraftPayload().details,
            })
        })
        .then(res => {
            if (!res.ok) {
                throw new Error('Failed to preview worksheet.');
            }
            return res.json();
        })
        .then(data => {
            if (data.status === 'success') {
                this.renderWorksheet(data);
            } else {
                toastr.error(data.message);
            }
        })
        .catch(err => {
            toastr.error(err.message);
        });
    },

    getDraftPayload() {
        const details = [];
        document.querySelectorAll('#be-details-tbody tr').forEach(tr => {
            if (!tr.dataset.id && !tr.dataset.productId) {
                return;
            }

            const month1Input = tr.querySelector('[data-field="be_month1_unit"]');
            const month2Input = tr.querySelector('[data-field="be_month2_unit"]');
            const month3Input = tr.querySelector('[data-field="be_month3_unit"]');
            if (!month1Input || !month2Input || !month3Input) {
                return;
            }

            const item = {
                be_month1_unit: this.parseNumber(month1Input.value),
                be_month2_unit: this.parseNumber(month2Input.value),
                be_month3_unit: this.parseNumber(month3Input.value),
            };

            if (tr.dataset.id) {
                item.id = tr.dataset.id;
            }

            if (tr.dataset.productId) {
                item.product_id = tr.dataset.productId;
            }

            details.push(item);
        });
        return { details };
    },

    save(options = {}) {
        if (!this.headerId || !this.permissions.canEdit) {
            if (!options.silent) {
                toastr.warning('Tidak ada perubahan yang dapat disimpan.');
            }
            return Promise.resolve();
        }

        const silent = !!options.silent;
        if (!silent) {
            this.showLoading(true);
        }

        if (this.autoSaveRequest) {
            this.autoSaveRequest.abort();
        }

        const url = this.buildActionUrl(this.urls.saveTemplate, this.headerId);
        const payload = this.getDraftPayload();
        const controller = new AbortController();
        this.autoSaveRequest = controller;

        const requestPromise = fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken
            },
            body: JSON.stringify(payload),
            signal: controller.signal
        })
        .then(res => {
            if (!res.ok) throw new Error('Failed to save draft.');
            return res.json();
        })
        .then(data => {
            if (data.status === 'success') {
                this.hasPendingChanges = false;
                if (!silent) {
                    toastr.success(data.message);
                }
            } else {
                toastr.error(data.message);
            }
        })
        .catch(err => {
            if (err.name !== 'AbortError') {
                toastr.error(err.message);
            }
        })
        .finally(() => {
            if (this.autoSaveRequest === controller) {
                this.autoSaveRequest = null;
            }

            if (!silent) {
                this.showLoading(false);
            }
        });

        this.autoSavePromise = requestPromise.finally(() => {
            if (this.autoSavePromise === requestPromise) {
                this.autoSavePromise = null;
            }
        });

        return this.autoSavePromise;
    },

    submit() {
        if (!this.headerId || !this.permissions.canSubmit) {
            toastr.error('Anda tidak memiliki akses untuk mengirim worksheet ini ke Review.');
            return;
        }

        // Simpan draf terlebih dahulu untuk pastikan data terbaru
        this.showLoading(true);
        const saveUrl = this.buildActionUrl(this.urls.saveTemplate, this.headerId);
        const payload = this.getDraftPayload();

        fetch(saveUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken
            },
            body: JSON.stringify(payload)
        })
        .then(res => {
            if (!res.ok) throw new Error('Gagal menyimpan sebelum submit.');
            return res.json();
        })
        .then(data => {
            if (data.status === 'success') {
                Swal.fire({
                    title: this.translations.confirmTitle,
                    text: this.translations.confirmSubmit,
                    icon: 'question',
                    showCancelButton: true,
                    confirmButtonColor: '#1a472a',
                    cancelButtonColor: '#6c757d',
                    confirmButtonText: this.translations.btnYes,
                    cancelButtonText: this.translations.btnCancel,
                    reverseButtons: true
                }).then((result) => {
                    if (result.isConfirmed) {
                        this.showLoading(true);
                        const submitUrl = this.buildActionUrl(this.urls.submitTemplate, this.headerId);

                        fetch(submitUrl, {
                            method: 'POST',
                            headers: {
                                'X-CSRFToken': csrftoken
                            }
                        })
                        .then(res => res.json())
                        .then(resData => {
                            if (resData.status === 'success') {
                                toastr.success(resData.message);
                                setTimeout(() => {
                                    window.location.reload();
                                }, 1200);
                            } else {
                                toastr.error(resData.message);
                                this.showLoading(false);
                            }
                        })
                        .catch(err => {
                            toastr.error(err.message);
                            this.showLoading(false);
                        });
                    } else {
                        this.showLoading(false);
                    }
                });
            } else {
                toastr.error(data.message);
                this.showLoading(false);
            }
        })
        .catch(err => {
            toastr.error(err.message);
            this.showLoading(false);
        });
    },

    approve() {
        if (!this.headerId || !this.permissions.canApprove) {
            toastr.error('Anda tidak memiliki akses untuk menyelesaikan worksheet ini.');
            return;
        }

        Swal.fire({
            title: this.translations.confirmTitle,
            text: this.translations.confirmApprove,
            icon: 'question',
            showCancelButton: true,
            confirmButtonColor: '#1a472a',
            cancelButtonColor: '#6c757d',
            confirmButtonText: this.translations.btnYes,
            cancelButtonText: this.translations.btnCancel,
            reverseButtons: true
        }).then((result) => {
            if (result.isConfirmed) {
                this.showLoading(true);
                const url = this.buildActionUrl(this.urls.approveTemplate, this.headerId);

                fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': csrftoken
                    }
                })
                .then(res => res.json())
                .then(data => {
                    if (data.status === 'success') {
                        toastr.success(data.message);
                        setTimeout(() => {
                            window.location.reload();
                        }, 1200);
                    } else {
                        toastr.error(data.message);
                        this.showLoading(false);
                    }
                })
                .catch(err => {
                    toastr.error(err.message);
                    this.showLoading(false);
                });
            }
        });
    },

    reject() {
        // Tidak digunakan di flow baru
        toastr.warning('Fitur reject tidak tersedia pada flow ini.');
    }
};

$(document).ready(function() {
    BestEstimate.init();
});
