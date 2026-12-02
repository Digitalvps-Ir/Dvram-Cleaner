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
	proc_unavailable: _('Memory statistics are unavailable.'),
	invalid_request: _('The request is invalid.'),
	invalid_mode: _('Select a supported cache type.'),
	cache_unavailable: _('The kernel cache control is unavailable.'),
	cooldown_unavailable: _('The cache reclaim timer is unavailable.'),
	lock_failed: _('The action lock is unavailable.'),
	busy: _('Another memory action is running.'),
	sync_failed: _('Disk synchronization failed. The cache was kept.'),
	reclaim_failed: _('The kernel rejected the cache request.'),
	reclaimed: _('The kernel accepted the cache reclaim request.'),
	zram_missing: _('Install the official zram-swap package to use this feature.'),
	zram_inactive: _('Start zram before compacting it.'),
	swap_in_use: _('zram still holds swap pages. Stop was blocked to avoid memory pressure.'),
	already_active: _('zram is already active.'),
	already_stopped: _('zram is already stopped.'),
	invalid_action: _('The action is unsupported.'),
	zram_action_failed: _('The zram action could not be verified. Check System Log.'),
	zram_start: _('zram started.'),
	zram_stop: _('zram stopped.'),
	zram_compact: _('The compaction request completed.'),
	zram_enable: _('zram will start at boot.'),
	zram_disable: _('zram boot startup is disabled.'),
	invalid_size: _('Enter a whole MiB value up to twice the reported RAM, or leave it empty.'),
	invalid_priority: _('Enter a priority from 0 to 32767, or leave it empty.'),
	invalid_algorithm: _('Select an algorithm available on this router.'),
	pending_settings: _('Apply or discard pending System settings before saving zram settings.'),
	settings_failed: _('Could not save zram settings. Check for pending settings.'),
	settings_saved: _('zram settings saved. They take effect the next time it starts.')
};

const unavailable = '—';
const mib = (n, divisor = 1024) => Number.isFinite(n)
	? (n / divisor).toFixed(1).replace(/^-0\.0$/, '0.0') + ' MiB' : unavailable;

function table(rows) {
	return E('table', { class: 'table dvram-table' }, rows.map(([name, value]) => {
		const text = String(value ?? unavailable);
		return E('tr', { class: 'tr' }, [
			E('th', { class: 'td', scope: 'row' }, name),
			E('td', { class: 'td', dir: /^[-\d]/.test(text) ? 'ltr' : 'auto' }, text)
		]);
	}));
}

function button(label, click, disabled, primary) {
	return E('button', { type: 'button', class: primary ? 'cbi-button cbi-button-action' : 'cbi-button',
		disabled: disabled ? 'disabled' : null, click }, label);
}

function section(title, children) {
	return E('section', { class: 'cbi-section' }, [E('h3', {}, title), ...children]);
}

function details(title, children) {
	return E('details', {}, [E('summary', {}, title), ...children]);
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
	const rows = [
		[_('Available RAM'), mib(m.MemAvailable) + ' / ' + mib(m.MemTotal)],
		[_('Swap used / total'), mib(usedSwap) + ' / ' + mib(m.SwapTotal)]
	];
	const oom = state.counters?.oom_kill;
	if (oom > 0)
		rows.push([_('OOM kills since boot'), oom]);
	return section(_('Memory'), [
		...(valid ? [E('meter', { 'aria-label': _('Available RAM'), min: 0, max: m.MemTotal,
			low: m.MemTotal / 10, optimum: m.MemTotal, value: available })] : []),
		table(rows),
		...(valid && available < m.MemTotal / 10 ? [E('p', { class: 'alert-message warning' },
			_('Available RAM is below 10%.'))] : [])
	]);
}

function memoryDetails({ memory: m, counters: c = {} }) {
	return details(_('Memory details'), [table([
		[_('Free RAM'), mib(m.MemFree)],
		[_('Page cache'), mib(m.Cached)],
		[_('Reclaimable kernel slab'), mib(m.SReclaimable)],
		[_('Dirty data'), mib(m.Dirty)],
		[_('OOM kills since boot'), c.oom_kill],
		[_('Pages swapped in / out since boot'), (c.pswpin ?? unavailable) + ' / ' + (c.pswpout ?? unavailable)]
	])]);
}

function device(d) {
	const size = n => mib(n, 1048576);
	return E('div', {}, [
		E('h4', {}, d.name + ' · ' + (d.active == null ? unavailable : d.active ? _('Active') : _('Inactive'))),
		table([
			[_('Logical capacity'), size(d.capacity)],
			[_('Swap used'), mib(d.active == null ? null : d.swapUsedKiB)],
			[_('Original data'), size(d.original)],
			[_('Compressed data'), size(d.compressed)],
			[_('RAM allocated'), size(d.allocated)],
			[_('Estimated memory saved'), size(d.original == null || d.allocated == null ? null : d.original - d.allocated)],
			[_('Peak allocation'), size(d.peak)],
			[_('Algorithm'), d.algorithm || unavailable],
			[_('Swap priority'), d.active ? d.priority : unavailable]
		]),
		details(_('Compression details'), [table([
			[_('Compression ratio'), d.compressed > 0 ? (d.original / d.compressed).toFixed(2) + '×' : unavailable],
			[_('Allocator overhead'), size(d.allocated >= d.compressed ? d.allocated - d.compressed : null)],
			[_('Allocator efficiency'), d.allocated > 0 ? Math.round(100 * d.compressed / d.allocated) + '%' : unavailable],
			[_('Memory limit'), d.limit ? size(d.limit) : _('Unlimited')],
			[_('Same pages'), d.samePages],
			[_('Pages compacted'), d.compactedPages],
			[_('Free pages discarded'), d.freedPages]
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
		this.dashboardOverview = E('div');
		this.dashboardTools = E('div');
		this.dashboardAdvanced = details(_('Advanced tools'), [this.dashboardTools]);
		this.dashboardAdvanced.classList.add('dvram-advanced');
		this.dashboardAdvanced.addEventListener('toggle', () => {
			if (!this.dashboardAdvanced.open)
				this.dashboardZramOpen = false;
			this.dashboardPaintTools();
		});
		this.dashboardMode = null;
		this.dashboardRoot = E('div', { id: 'dvram-cleaner',
			dir: /^fa(?:[-_]|$)/i.test(document.documentElement.lang) ? 'rtl' : null
		}, [this.dashboardOverview, this.dashboardAdvanced]);
		this.dashboardPaint();
		return this.dashboardRoot;
	},

	dashboardPaint() {
		dom.content(this.dashboardOverview, [
			E('div', { class: 'dvram-heading' }, [
				E('h2', {}, _('Dvram Cleaner')), button(_('Refresh'), () => this.dashboardUpdate(), this.dashboardBusy)
			]),
			E('div', { 'aria-live': 'polite' }, this.dashboardNotice
				? E('div', { class: 'alert-message ' + (this.dashboardNotice.ok ? 'success' : 'warning') }, this.dashboardNotice.text) : []),
			...(this.dashboardState?.ok ? [overview(this.dashboardState)]
				: [E('p', {}, this.dashboardState === undefined ? _('Refresh to read memory statistics.')
					: _('Memory statistics could not be loaded.'))])
		]);
		this.dashboardPaintTools();
	},

	dashboardPaintTools() {
		this.dashboardAdvanced.hidden = !this.dashboardState?.ok;
		dom.content(this.dashboardTools, this.dashboardAdvanced.open && this.dashboardState?.ok ? [
			this.dashboardCachePanel(), this.dashboardZramPanel(), memoryDetails(this.dashboardState)
		] : []);
	},

	async dashboardUpdate(action) {
		if (this.dashboardBusy || document.hidden || !this.dashboardRoot.isConnected || (action && !this.dashboardAllowed))
			return;
		this.dashboardBusy = true;
		this.dashboardNotice = null;
		this.dashboardRoot.setAttribute('aria-busy', 'true');
		for (const control of this.dashboardRoot.querySelectorAll('button:not(:disabled)'))
			control.disabled = true;
		if (action) {
			try {
				const result = await action();
				const text = result?.code === 'cooldown'
					? _('Please wait %s seconds before reclaiming cache again.').format(result.seconds)
					: messages[result?.code] || _('The result could not be verified. Check the current state before retrying.');
				this.dashboardNotice = { ok: result?.ok === true, text };
			}
			catch {
				this.dashboardNotice = { ok: false, text: _('The request was interrupted. Check the current state before retrying.') };
			}
		}
		try {
			this.dashboardState = document.hidden || !this.dashboardRoot.isConnected ? undefined
				: await (this.dashboardAdvanced.open && this.dashboardZramOpen ? status() : summary());
		}
		catch {
			this.dashboardState = null;
			if (!this.dashboardNotice)
				this.dashboardNotice = { ok: false, text: _('Could not refresh memory statistics.') };
		}
		this.dashboardBusy = false;
		this.dashboardRoot.removeAttribute('aria-busy');
		if (this.dashboardRoot.isConnected)
			this.dashboardPaint();
	},

	dashboardAction(label, description, invoke, disabled = false, primary = false) {
		return button(label, event => {
			if (this.dashboardBusy)
				return;
			const trigger = event.currentTarget;
			ui.showModal(label, [
				E('p', {}, description),
				E('div', { class: 'right dvram-confirm-actions' }, [
					button(_('Cancel'), () => { ui.hideModal(); trigger.focus(); }),
					button(label, () => {
						ui.hideModal();
						return this.dashboardUpdate(invoke);
					}, false, true)
				])
			], 'dvram-modal', this.dashboardRoot.dir === 'rtl' ? 'dvram-rtl' : 'dvram-ltr');
		}, disabled || this.dashboardBusy || !this.dashboardAllowed, primary);
	},

	dashboardCachePanel() {
		const mode = this.dashboardMode ??= options([
			['all', _('File cache and reclaimable slab')],
			['files', _('File cache only')],
			['slab', _('Reclaimable slab only')]
		], _('Cache type'));
		return section(_('Manual cache reclaim'), [
			buttons([mode, this.dashboardAction(_('Reclaim cache'), _('Run a one-time cache reclaim?') + ' ' +
				_('Writes pending data before asking the kernel to release the selected cache. Rebuilding cache may temporarily increase disk I/O.'),
				() => reclaim(mode.value), false, true)])
		]);
	},

	dashboardZramPanel() {
		const toggle = button(this.dashboardZramOpen ? _('Hide zram details') : _('Load zram details'), () => {
			if (document.hidden || !this.dashboardRoot.isConnected)
				return;
			this.dashboardZramOpen = !this.dashboardZramOpen;
			if (this.dashboardZramOpen)
				return this.dashboardUpdate();
			this.dashboardPaintTools();
		}, this.dashboardBusy);
		const z = this.dashboardZramOpen && this.dashboardState.zram;
		if (!z)
			return section(_('zram'), [toggle]);
		const devices = z.devices || [];
		const cards = devices.map(device);
		if (!z.installed)
			return section(_('zram'), [toggle, E('p', {}, messages.zram_missing), ...cards]);

		const active = devices.some(d => d.active);
		const unknown = devices.some(d => d.active == null);
		const used = devices.some(d => d.active && d.swapUsedKiB > 0);
		const controls = [
			['start', _('Start zram'), _('Start compressed RAM swap now?'), active || unknown],
			['stop', _('Stop empty zram'), _('Deactivate zram if it holds no swap pages?'), !active || used || unknown],
			['compact', _('Compact zram'), _('Compact zram memory? This may briefly increase CPU load.'), !active || unknown],
			[z.boot ? 'disable' : 'enable', z.boot ? _('Disable at boot') : _('Enable at boot'),
				_('Change whether zram starts during boot?'), false]
		];

		return section(_('zram'), [
			toggle,
			E('p', {}, z.boot ? _('Starts at boot') : _('Starts on demand')),
			...cards,
			buttons(controls.map(([command, label, description, disabled]) =>
				this.dashboardAction(label, description, () => control(command), disabled, command === 'start'))),
			...(used ? [E('p', {}, _('Stop becomes available when zram holds no swap pages.'))] : []),
			this.dashboardZramSettings(z, devices)
		]);
	},

	dashboardZramSettings(z, devices) {
		const choices = new Set(['lzo']);
		for (const d of devices)
			for (const value of (d.algorithms || '').replace(/[\[\]]/g, '').split(/\s+/))
				if (value) choices.add(value);
		if (z.algorithm) choices.add(z.algorithm);

		const label = (name, field) => E('label', {}, [name, ' ', field]);
		const number = (value, placeholder, min, max) => E('input', {
			class: 'cbi-input-text', type: 'number', step: '1', min, max, placeholder, value
		});
		const size = number(z.size, _('Automatic'), 1, Math.floor(this.dashboardState.memory.MemTotal / 512));
		const priority = number(z.priority, '100', 0, 32767);
		const algorithm = options([['', _('Default (LZO)')], ...Array.from(choices, name => [name, name])]);
		algorithm.value = z.algorithm || '';

		const save = this.dashboardAction(_('Save zram settings'), _('Save these options for the next start?'),
			() => settings(size.value, algorithm.value, priority.value), false, true);
		save.addEventListener('click', event => {
			if (!size.reportValidity() || !priority.reportValidity())
				event.stopImmediatePropagation();
		}, true);

		return details(_('Settings for next start'), [
			E('p', {}, _('Saving changes only the zram options. An active zram device keeps its current settings.')),
			E('div', { class: 'dvram-settings' }, [label(_('Capacity (MiB)'), size),
				label(_('Compression algorithm'), algorithm), label(_('Priority'), priority), save])
		]);
	}
});
