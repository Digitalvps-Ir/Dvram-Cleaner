/* SPDX-License-Identifier: GPL-2.0-only */
'use strict';
'require view';
'require rpc';
'require ui';
'require dom';

function method(name, ...params) {
	return rpc.declare({ object: 'dvram-cleaner', method: name, params, reject: true });
}

const status = method('status');
const summary = method('status_summary');
const reclaim = method('reclaim', 'mode');
const control = method('zram_action', 'action');
const settings = method('zram_settings', 'size', 'algorithm', 'priority');

const messages = {
	proc_unavailable: 'Memory statistics are unavailable.',
	invalid_request: 'The request is invalid.',
	invalid_mode: 'Select a supported cache type.',
	cache_unavailable: 'The kernel cache control is unavailable.',
	cooldown_unavailable: 'The cache reclaim timer is unavailable.',
	lock_failed: 'The action lock is unavailable.',
	busy: 'Another memory action is running.',
	sync_failed: 'Disk synchronization failed. The cache was kept.',
	reclaim_failed: 'The kernel rejected the cache request.',
	reclaimed: 'The kernel accepted the cache reclaim request.',
	zram_missing: 'Install the official zram-swap package to use this feature.',
	zram_inactive: 'Start zram before compacting it.',
	zram_stop_unsafe: 'OpenWrt could also stop another swap entry with zram in its name. No swap was changed.',
	swap_in_use: 'zram still holds swap pages. Stop was blocked to avoid memory pressure.',
	already_active: 'zram is already active.',
	already_stopped: 'zram is already stopped.',
	zram_state_unavailable: 'The default zram device could not be checked. Swap was not started.',
	zram_device_in_use: 'zram0 is already configured. Swap was not started to avoid resetting it.',
	invalid_action: 'The action is unsupported.',
	zram_action_failed: 'The zram action could not be verified. Check System Log.',
	zram_start: 'zram started.',
	zram_stop: 'zram stopped.',
	zram_compact: 'The compaction request completed.',
	zram_enable: 'zram will start at boot.',
	zram_disable: 'zram boot startup is disabled.',
	invalid_size: 'Enter a whole MiB value up to twice the reported RAM, or leave it empty.',
	invalid_priority: 'Enter a priority from 0 to 32767, or leave it empty.',
	invalid_algorithm: 'Select an algorithm available on this router.',
	pending_settings: 'Apply or discard pending System settings before saving zram settings.',
	settings_failed: 'Could not save zram settings. Check for pending settings.',
	settings_saved: 'zram settings saved. They take effect the next time it starts.'
};

const unavailable = '—';
const mib = (n, divisor = 1024, unit = ' MiB') => Number.isFinite(n)
	? (n / divisor).toFixed(1).replace(/^-0\.0$/, '0.0') + unit : unavailable;

function table(rows) {
	return E('table', { class: 'dvram-table' }, rows.map(([name, value]) => {
		const text = String(value ?? unavailable);
		return E('tr', { class: 'tr' }, [
			E('th', { class: 'td', scope: 'row' }, name),
			E('td', { class: 'td', dir: /^[-\d]/.test(text) ? 'ltr' : 'auto' }, text)
		]);
	}));
}

function button(label, click, disabled, variant = '') {
	return E('button', { type: 'button', class: ('cbi-button ' + variant).trim(),
		disabled: disabled ? 'disabled' : null, click }, label);
}

function section(title, children) {
	return E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, title), ...children]);
}

function details(title, children) {
	return E('details', { class: 'dvram-details' }, [E('summary', {}, title), ...children]);
}

function buttons(children) {
	return E('div', { class: 'dvram-controls' }, children);
}

function overview(state) {
	const m = state.memory;
	const usedSwap = Number.isFinite(m.SwapTotal) && Number.isFinite(m.SwapFree)
		? Math.max(0, m.SwapTotal - m.SwapFree) : null;
	const valid = m.MemTotal > 0 && Number.isFinite(m.MemAvailable) && m.MemAvailable >= 0;
	const available = valid ? Math.min(m.MemAvailable, m.MemTotal) : null;
	const oom = state.counters?.oom_kill;
	const reading = (label, amount, total, low = 0) => {
		const ratio = total > 0 && Number.isFinite(amount) ? Math.min(1, amount / total) : null;
		return [E('div', { class: 'dvram-reading' }, [
			E('strong', { class: 'v-meter-big' }, ratio == null ? unavailable : Math.round(ratio * 100) + '%'),
			E('span', { class: 'v-meter-sub' }, mib(amount, 1024, '') + ' / ' + mib(total))
		]), ...(ratio == null ? [] : [E('meter', { 'aria-label': label, min: 0, max: total,
			low, optimum: total, value: ratio * total })])];
	};
	return E('div', { class: 'dvram-overview' }, [
		section('Available RAM', [...reading('Available RAM', valid ? m.MemAvailable : null, m.MemTotal, m.MemTotal / 10),
			...(valid && available < m.MemTotal / 10 ? [E('p', { class: 'alert-message warning' },
				'Available RAM is below 10%.')] : [])]),
		section('Swap used / total', [...reading('Swap used', usedSwap, m.SwapTotal),
			...(oom > 0 ? [E('p', { class: 'alert-message warning' }, 'OOM kills since boot' + ' · ' + oom)] : [])])
	]);
}

function memoryDetails({ memory: m, counters: c = {} }) {
	return section('Memory details', [table([
		['Free RAM', mib(m.MemFree)],
		['Page cache', mib(m.Cached)],
		['Reclaimable kernel slab', mib(m.SReclaimable)],
		['Dirty data', mib(m.Dirty)],
		['OOM kills since boot', c.oom_kill],
		['Pages swapped in / out since boot', (c.pswpin ?? unavailable) + ' / ' + (c.pswpout ?? unavailable)]
	])]);
}

function device(d) {
	const size = n => mib(n, 1048576);
	const validCompression = Number.isFinite(d.original) && d.compressed > 0;
	const validAllocation = Number.isFinite(d.allocated) && Number.isFinite(d.compressed) && d.allocated >= d.compressed;
	return section(E('bdi', {}, d.name + ' · ' + (d.active == null ? unavailable : d.active ? 'Active' : 'Inactive')), [
		table([
			['Logical capacity', size(d.capacity)],
			['Swap used', mib(d.active == null ? null : d.swapUsedKiB)],
			['Original data', size(d.original)],
			['Compressed data', size(d.compressed)],
			['RAM allocated', size(d.allocated)],
			['Estimated memory saved', size(d.original == null || d.allocated == null ? null : d.original - d.allocated)],
			['Peak allocation', size(d.peak)],
			['Algorithm', d.algorithm || unavailable],
			['Swap priority', d.active ? d.priority : unavailable]
		]),
		details('Compression details', [table([
			['Compression ratio', validCompression ? (d.original / d.compressed).toFixed(2) + '×' : unavailable],
			['Allocator overhead', size(validAllocation ? d.allocated - d.compressed : null)],
			['Allocator efficiency', validAllocation && d.allocated > 0 ? Math.round(100 * d.compressed / d.allocated) + '%' : unavailable],
			['Memory limit', d.limit === 0 ? 'Unlimited' : size(d.limit)],
			['Same pages', d.samePages],
			['Pages compacted', d.compactedPages],
			['Free or discarded pages', d.freedPages]
		])])
	]);
}

function options(items, label) {
	return E('select', { class: 'cbi-input-select', 'aria-label': label },
		items.map(([value, name]) => E('option', { value }, name)));
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	load() {
		return document.hidden ? undefined : summary().catch(() => null);
	},

	render(state) {
		if (!document.getElementById('dvram-cleaner-style')) {
			document.head.append(E('link', { id: 'dvram-cleaner-style', rel: 'stylesheet',
				href: L.resource('dvram-cleaner/layout.css') }));
		}
		this.dashboardState = state;
		this.dashboardZramOpen = false;
		this.dashboardAllowed = L.hasViewPermission() === true;
		this.dashboardSelected = 0;
		this.dashboardItems = [
			['overview', 'Overview', () => overview(this.dashboardState)],
			['memory', 'Memory', () => memoryDetails(this.dashboardState)],
			['cache', 'Cache', () => this.dashboardCachePanel()],
			['zram', 'zram', () => this.dashboardZramPanel()]
		].map(([key, title, paint], index) => ({ key, paint,
			tab: E('a', { href: '#dvram-panel-' + key, role: 'tab', id: 'dvram-tab-' + key,
				'aria-controls': 'dvram-panel-' + key, click: event => { event.preventDefault(); this.dashboardSelect(index); },
				keydown: event => this.dashboardTabKey(event, index) }, title),
			panel: E('div', { role: 'tabpanel', id: 'dvram-panel-' + key,
				'aria-labelledby': 'dvram-tab-' + key, tabindex: 0 })
		}));
		this.dashboardTabs = E('ul', { class: 'cbi-tabmenu dvram-tabs', role: 'tablist', 'aria-label': 'Memory tools' },
			this.dashboardItems.map(item => E('li', { role: 'presentation' }, item.tab)));
		this.dashboardFeedback = E('div', { 'aria-live': 'polite' });
		this.dashboardEmpty = E('p', { class: 'alert-message warning' });
		this.dashboardRefresh = button('Refresh', () => this.dashboardUpdate(), false, 'cbi-button-reload');
		this.dashboardMode = null;
		this.dashboardRoot = E('div', { id: 'dvram-cleaner', class: 'dvram-shell', lang: 'en', dir: 'ltr'
		}, [E('h2', {}, 'Dvram Cleaner'),
			E('div', { class: 'dvram-toolbar' }, [this.dashboardTabs, this.dashboardRefresh]),
			this.dashboardFeedback, this.dashboardEmpty,
			...this.dashboardItems.map(item => item.panel)]);
		this.dashboardPaint();
		return this.dashboardRoot;
	},

	dashboardPaint() {
		const ready = !!this.dashboardState?.ok;
		this.dashboardRefresh.disabled = !!this.dashboardBusy;
		this.dashboardTabs.hidden = !ready;
		this.dashboardEmpty.hidden = ready;
		if (!ready)
			this.dashboardEmpty.textContent = this.dashboardState === undefined ? 'Refresh to read memory statistics.'
				: 'Memory statistics could not be loaded.';
		dom.content(this.dashboardFeedback, this.dashboardNotice ? E('div', {
			class: 'alert-message ' + (this.dashboardNotice.ok ? 'success' : 'warning')
		}, this.dashboardNotice.text) : []);
		this.dashboardPaintPanel();
	},

	dashboardPaintPanel() {
		for (const [index, item] of this.dashboardItems.entries()) {
			const selected = this.dashboardSelected === index;
			item.tab.tabIndex = selected ? 0 : -1;
			item.tab.parentElement.className = selected ? 'cbi-tab' : 'cbi-tab-disabled';
			item.tab.setAttribute('aria-selected', String(selected));
			const visible = selected && this.dashboardState?.ok;
			item.panel.hidden = !visible;
			if (visible || item.panel.hasChildNodes())
				dom.content(item.panel, visible ? item.paint() : []);
		}
	},

	dashboardSelect(index) {
		if (this.dashboardSelected === index)
			return;
		this.dashboardSelected = index;
		this.dashboardZramOpen = false;
		this.dashboardPaintPanel();
	},

	dashboardTabKey(event, index) {
		const count = this.dashboardItems.length;
		let next;
		switch (event.key) {
		case ' ': next = index; break;
		case 'Home': next = 0; break;
		case 'End': next = count - 1; break;
		case 'ArrowRight': next = (index + 1) % count; break;
		case 'ArrowLeft': next = (index + count - 1) % count; break;
		default: return;
		}
		event.preventDefault();
		this.dashboardSelect(next);
		this.dashboardItems[next].tab.focus();
	},

	async dashboardUpdate(action) {
		if (this.dashboardBusy || document.hidden || !this.dashboardRoot.isConnected || (action && !this.dashboardAllowed))
			return;
		this.dashboardBusy = true;
		this.dashboardNotice = null;
		this.dashboardRoot.setAttribute('aria-busy', 'true');
		for (const control of this.dashboardRoot.querySelectorAll('button:not([role="tab"]):not(:disabled)'))
			control.disabled = true;
		if (action) {
			try {
				const result = await action();
				const text = result?.code === 'cooldown'
					? 'Please wait %s seconds before reclaiming cache again.'.format(result.seconds)
					: messages[result?.code] || 'The result could not be verified. Check the current state before retrying.';
				this.dashboardNotice = { ok: result?.ok === true, text };
			}
			catch {
				this.dashboardNotice = { ok: false, text: 'The request was interrupted. Check the current state before retrying.' };
			}
		}
		try {
			this.dashboardState = document.hidden || !this.dashboardRoot.isConnected ? undefined
				: await (this.dashboardZramOpen ? status() : summary());
		}
		catch {
			this.dashboardState = null;
			if (!this.dashboardNotice)
				this.dashboardNotice = { ok: false, text: 'Could not refresh memory statistics.' };
		}
		this.dashboardBusy = false;
		this.dashboardRoot.removeAttribute('aria-busy');
		if (this.dashboardRoot.isConnected)
			this.dashboardPaint();
	},

	dashboardAction(label, description, invoke, disabled = false, variant = '', confirmVariant = 'cbi-button-apply') {
		return button(label, event => {
			if (this.dashboardBusy)
				return;
			const trigger = event.currentTarget;
			ui.showModal(E('span', { lang: 'en' }, label), [
				E('p', { lang: 'en' }, description),
				E('div', { class: 'button-row dvram-confirm-actions', lang: 'en' }, [
					button('Cancel', () => { ui.hideModal(); trigger.focus(); }),
					button(label, () => {
						ui.hideModal();
						return this.dashboardUpdate(invoke);
					}, false, confirmVariant)
				])
			], 'dvram-modal');
		}, disabled || this.dashboardBusy || !this.dashboardAllowed, variant);
	},

	dashboardCachePanel() {
		const mode = this.dashboardMode ??= options([
			['all', 'File cache and reclaimable slab'],
			['files', 'File cache only'],
			['slab', 'Reclaimable slab only']
		], 'Cache type');
		return section('Manual cache reclaim', [
			E('p', { class: 'cbi-section-descr' }, 'Rebuilding cache may temporarily increase disk I/O.'),
			buttons([E('label', { class: 'dvram-field' }, ['Cache type', mode]),
				this.dashboardAction('Reclaim cache', 'Run a one-time cache reclaim?' + ' ' +
				'File cache modes synchronize pending writes first. Rebuilding cache may temporarily increase disk I/O.',
				() => reclaim(mode.value), false, 'cbi-button-action important', 'cbi-button-negative important')])
		]);
	},

	dashboardZramPanel() {
		const toggle = button(this.dashboardZramOpen ? 'Hide zram details' : 'Load zram details', () => {
			if (document.hidden || !this.dashboardRoot.isConnected)
				return;
			this.dashboardZramOpen = !this.dashboardZramOpen;
			if (this.dashboardZramOpen)
				return this.dashboardUpdate();
			this.dashboardPaintPanel();
		}, this.dashboardBusy);
		const z = this.dashboardZramOpen && this.dashboardState.zram;
		if (!z)
			return section('zram', [toggle]);
		const devices = z.devices || [];
		const cards = devices.map(device);
		if (!z.installed)
			return section('zram', [toggle, E('p', {}, messages.zram_missing), ...cards]);

		const active = devices.some(d => d.active);
		const unknown = devices.some(d => d.active == null);
		const used = devices.some(d => d.active && d.swapUsedKiB > 0);
		const controls = [
			['start', 'Start zram', 'Start compressed RAM swap now?', active || unknown],
			['stop', 'Stop empty zram', 'Deactivate zram if it holds no swap pages?', !active || used || unknown],
			['compact', 'Compact zram', 'Compact zram memory? This may briefly increase CPU load.', !active || unknown],
			[z.boot ? 'disable' : 'enable', z.boot ? 'Disable at boot' : 'Enable at boot',
				'Change whether zram starts during boot?', false]
		];

		return [section('zram', [
			E('div', { class: 'dvram-status' }, [E('span', {}, z.boot ? 'Starts at boot' : 'Starts on demand'), toggle]),
			buttons(controls.map(([command, label, description, disabled]) =>
				this.dashboardAction(label, description, () => control(command), disabled,
					command === 'start' ? 'cbi-button-action important' : ''))),
			...(used ? [E('p', { class: 'alert-message notice' }, 'Stop becomes available when zram holds no swap pages.')] : [])
		]), ...cards, section('zram configuration', [this.dashboardZramSettings(z, devices)])];
	},

	dashboardZramSettings(z, devices) {
		const choices = new Set(['lzo']);
		for (const d of devices)
			for (const value of (d.algorithms || '').replace(/[\[\]]/g, '').split(/\s+/))
				if (value) choices.add(value);
		if (z.algorithm) choices.add(z.algorithm);

		const label = (name, field) => E('label', { class: 'dvram-field' }, [name, field]);
		const number = (value, placeholder, min, max) => E('input', {
			class: 'cbi-input-text', type: 'number', step: '1', min, max, placeholder, value
		});
		const size = number(z.size, 'Automatic', 1, Math.floor(this.dashboardState.memory.MemTotal / 512));
		const priority = number(z.priority, '100', 0, 32767);
		const algorithm = options([['', 'Default (LZO)'], ...Array.from(choices, name => [name, name])]);
		algorithm.value = z.algorithm || '';

		const save = this.dashboardAction('Save zram settings', 'Save these options for the next start?',
			() => settings(size.value, algorithm.value, priority.value), false, 'cbi-button-save important');
		save.addEventListener('click', event => {
			if (!size.reportValidity() || !priority.reportValidity())
				event.stopImmediatePropagation();
		}, true);

		return details('Settings for next start', [
			E('p', {}, 'Saving changes only the zram options. An active zram device keeps its current settings.'),
			E('div', { class: 'dvram-settings' }, [label('Capacity (MiB)', size),
				label('Compression algorithm', algorithm), label('Priority', priority), save])
		]);
	}
});
