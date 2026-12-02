/* SPDX-License-Identifier: GPL-2.0-only */
'use strict';
'require view';
'require rpc';
'require ui';
'require dom';

const snapshot = rpc.declare({
	object: 'dvram-cleaner', method: 'status', reject: true
});
const reclaim = rpc.declare({
	object: 'dvram-cleaner', method: 'reclaim', params: ['mode'], reject: true
});
const zramAction = rpc.declare({
	object: 'dvram-cleaner', method: 'zram_action', params: ['action'], reject: true
});
const zramSettings = rpc.declare({
	object: 'dvram-cleaner', method: 'zram_settings',
	params: ['size', 'algorithm', 'priority'], reject: true
});

const messages = {
	proc_unavailable: _('Memory statistics are unavailable.'),
	invalid_request: _('The request is invalid.'),
	invalid_mode: _('Select a supported cache type.'),
	cache_unavailable: _('The kernel cache control is unavailable.'),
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

function mib(value, divisor) {
	return typeof value === 'number' && Number.isFinite(value)
		? (value / divisor).toFixed(1) + ' MiB' : '—';
}

function row(title, value) {
	return E('div', { 'class': 'tr' }, [
		E('div', { 'class': 'td left', 'data-title': _('Metric') }, title),
		E('div', { 'class': 'td left', 'data-title': _('Value') }, String(value))
	]);
}

function table(items) {
	return E('div', { 'class': 'table' }, items.map(([label, value]) => row(label, value)));
}

function button(label, fn, disabled, important) {
	return E('button', {
		'type': 'button',
		'class': 'cbi-button ' + (important ? 'cbi-button-action' : 'cbi-button-neutral'),
		'disabled': disabled ? 'disabled' : null,
		'click': fn
	}, label);
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	load() {
		return snapshot().catch(() => null);
	},

	paint() {
		dom.content(this.panel, [
			E('div', { 'style': 'display:flex;align-items:center;justify-content:space-between;gap:0.6em;flex-wrap:wrap' }, [
				E('h2', {}, _('Dvram Cleaner')),
				button(_('Refresh'), () => this.refresh(), this.working, false)
			]),
			E('div', { 'aria-live': 'polite' }, this.notice
				? E('div', { 'class': this.notice.ok ? 'alert-message success' : 'alert-message warning' }, this.notice.text)
				: []),
			...(this.state?.ok ? [this.renderMemory(), this.renderReclaim(), this.renderZram()]
				: [E('p', {}, _('Memory statistics could not be loaded.'))])
		]);
	},

	render(data) {
		this.state = data;
		this.working = false;
		this.notice = null;
		this.canWrite = L.hasViewPermission() === true;
		this.panel = E('div', { 'id': 'dvram-cleaner' });
		this.paint();
		return this.panel;
	},

	async refresh() {
		if (this.working)
			return;
		this.working = true;
		this.notice = null;
		this.paint();
		try {
			this.state = await snapshot();
		}
		catch (err) {
			this.notice = { ok: false, text: _('Could not refresh memory statistics.') };
		}
		this.working = false;
		this.paint();
	},

	async run(call) {
		if (this.working || !this.canWrite)
			return;
		this.working = true;
		this.notice = null;
		this.paint();

		try {
			const result = await call();
			let message = messages[result?.code] || _('The result could not be verified. Check the current state before retrying.');
			if (result?.code === 'cooldown')
				message = _('Please wait %s seconds before reclaiming cache again.').format(result.seconds);
			this.notice = { ok: result?.ok === true, text: message };
		}
		catch (err) {
			this.notice = { ok: false, text: _('The request was interrupted. Check the current state before retrying.') };
		}
		try {
			this.state = await snapshot();
		}
		catch (err) {
			/* Keep the last snapshot so the operation result remains visible. */
		}
		this.working = false;
		this.paint();
	},

	confirm(title, description, label, call) {
		ui.showModal(title, [
			E('p', {}, description),
			E('div', { 'class': 'right' }, [
				button(_('Cancel'), () => ui.hideModal(), false, false), ' ',
				button(label, () => {
					ui.hideModal();
					return this.run(call);
				}, false, true)
			])
		]);
	},

	renderMemory() {
		const m = this.state.memory;
		const c = this.state.counters || {};
		const usedSwap = typeof m.SwapTotal === 'number' && typeof m.SwapFree === 'number'
			? Math.max(0, m.SwapTotal - m.SwapFree) : null;
		const available = typeof m.MemAvailable === 'number' && m.MemTotal > 0
			? Math.round(100 * m.MemAvailable / m.MemTotal) + '%' : '';
		const availableLabel = available
			? mib(m.MemAvailable, 1024) + ' (' + available + ')' : '—';
		return E('section', { 'class': 'cbi-section' }, [
			E('h3', {}, _('Memory')),
			table([
				[_('Available RAM'), availableLabel],
				[_('Total RAM'), mib(m.MemTotal, 1024)],
				[_('Free RAM'), mib(m.MemFree, 1024)],
				[_('File cache'), mib(m.Cached, 1024)],
				[_('Reclaimable kernel slab'), mib(m.SReclaimable, 1024)],
				[_('Dirty data'), mib(m.Dirty, 1024)],
				[_('Swap used / total'), mib(usedSwap, 1024) + ' / ' + mib(m.SwapTotal, 1024)],
				[_('OOM kills since boot'), c.oom_kill ?? '—'],
				[_('Pages swapped in / out since boot'), (c.pswpin ?? '—') + ' / ' + (c.pswpout ?? '—')]
			])
		]);
	},

	renderReclaim() {
		const mode = E('select', { 'class': 'cbi-input-select', 'aria-label': _('Cache type') }, [
			E('option', { 'value': 'all' }, _('File cache and reclaimable slab')),
			E('option', { 'value': 'files' }, _('File cache only')),
			E('option', { 'value': 'slab' }, _('Reclaimable slab only'))
		]);
		return E('section', { 'class': 'cbi-section' }, [
			E('h3', {}, _('Manual cache reclaim')),
			E('p', {}, _('Writes pending data before asking the kernel to release the selected cache. Rebuilding cache may temporarily increase disk I/O.')),
			E('div', { 'style': 'display:flex;align-items:center;gap:0.5em;flex-wrap:wrap' }, [
				mode,
				button(_('Reclaim cache'), () => {
					const selected = mode.value;
					this.confirm(_('Reclaim kernel cache'), _('Run a one-time cache reclaim?'), _('Reclaim cache'), () => reclaim(selected));
				}, this.working || !this.canWrite, true)
			])
		]);
	},

	renderZram() {
		const z = this.state.zram;
		const devices = z.devices || [];
		const active = devices.some(device => device.active);
		const usesSwap = devices.some(device => device.active && device.swapUsedKiB > 0);
		const locked = this.working || !this.canWrite;

		const renderDevice = device => {
			const ratio = device.compressed > 0 ? (device.original / device.compressed).toFixed(2) + '×' : '—';
			const overhead = device.allocated >= device.compressed ? device.allocated - device.compressed : null;
			const efficiency = device.allocated > 0 ? Math.round(100 * device.compressed / device.allocated) + '%' : '—';
			const savings = typeof device.original === 'number' && typeof device.allocated === 'number'
				? device.original - device.allocated : null;
			return E('div', {}, [
				E('h4', {}, device.name + ' · ' + (device.active ? _('Active') : _('Inactive'))),
				table([
					[_('Logical capacity'), mib(device.capacity, 1048576)],
					[_('Swap used'), mib(device.swapUsedKiB, 1024)],
					[_('Original data'), mib(device.original, 1048576)],
					[_('Compressed data'), mib(device.compressed, 1048576)],
					[_('RAM allocated'), mib(device.allocated, 1048576)],
					[_('Estimated memory saved'), mib(savings, 1048576)],
					[_('Peak allocation'), mib(device.peak, 1048576)],
					[_('Algorithm'), device.algorithm || '—'],
					[_('Swap priority'), device.active ? device.priority : '—']
				]),
				E('details', {}, [
					E('summary', {}, _('Compression details')),
					table([
						[_('Compression ratio'), ratio],
						[_('Allocator overhead'), mib(overhead, 1048576)],
						[_('Allocator efficiency'), efficiency],
						[_('Memory limit'), device.limit ? mib(device.limit, 1048576) : _('Unlimited')],
						[_('Same pages'), device.samePages ?? '—'],
						[_('Pages compacted'), device.compactedPages ?? '—'],
						[_('Free pages discarded'), device.freedPages ?? '—']
					])
				])
			]);
		};

		if (!z.installed)
			return E('section', { 'class': 'cbi-section' }, [
				E('h3', {}, _('zram')),
				E('p', {}, _('Install the official zram-swap package to use this feature.')),
				...devices.map(renderDevice)
			]);

		const bootAction = z.boot ? 'disable' : 'enable';
		const bootLabel = z.boot ? _('Disable at boot') : _('Enable at boot');
		const controls = E('div', { 'style': 'display:flex;gap:0.5em;flex-wrap:wrap' }, [
			button(_('Start'), () => this.confirm(_('Start zram'), _('Start compressed RAM swap now?'), _('Start'), () => zramAction('start')), locked || active, true),
			button(_('Stop empty zram'), () => this.confirm(_('Stop zram'), _('Deactivate zram if it holds no swap pages?'), _('Stop empty zram'), () => zramAction('stop')), locked || !active || usesSwap, false),
			button(_('Compact'), () => this.confirm(_('Compact zram'), _('Compact zram memory? This may briefly increase CPU load.'), _('Compact'), () => zramAction('compact')), locked || !active, false),
			button(bootLabel, () => this.confirm(_('zram boot setting'), _('Change whether zram starts during boot?'), bootLabel, () => zramAction(bootAction)), locked, false)
		]);
		return E('section', { 'class': 'cbi-section' }, [
			E('h3', {}, _('zram')),
			E('p', {}, z.boot ? _('Starts at boot') : _('Starts on demand')),
			...devices.map(renderDevice),
			controls,
			usesSwap ? E('p', {}, _('Stop becomes available when zram holds no swap pages.')) : null,
			this.renderSettings(z, devices, locked)
		]);
	},

	renderSettings(zram, devices, locked) {
		const options = new Set(['lzo']);
		for (const dev of devices)
			for (const name of dev.algorithms.trim().split(/\s+/))
				if (name)
					options.add(name.replace(/[\[\]]/g, ''));
		if (zram.algorithm)
			options.add(zram.algorithm);
		const fields = (title, input) => E('label', { 'style': 'display:flex;flex-direction:column;gap:0.25em' }, [title, input]);
		const size = E('input', { 'class': 'cbi-input-text', 'type': 'number', 'min': '1',
			'max': String(Math.floor(this.state.memory.MemTotal / 512)), 'step': '1',
			'placeholder': _('Automatic'), 'value': zram.size });
		const priority = E('input', { 'class': 'cbi-input-text', 'type': 'number', 'min': '0',
			'max': '32767', 'step': '1', 'placeholder': '100', 'value': zram.priority });
		const algorithm = E('select', { 'class': 'cbi-input-select' }, [
			E('option', { 'value': '' }, _('Default (LZO)')),
			...[...options].map(name => E('option', { 'value': name }, name))
		]);
		algorithm.value = zram.algorithm || '';

		return E('details', { 'style': 'margin-top:0.8em' }, [
			E('summary', {}, _('Settings for next start')),
			E('p', {}, _('Saving changes only the zram options. An active zram device keeps its current settings.')),
			E('div', { 'style': 'display:flex;gap:0.7em;align-items:end;flex-wrap:wrap' }, [
				fields(_('Capacity (MiB)'), size),
				fields(_('Compression algorithm'), algorithm),
				fields(_('Priority'), priority),
				button(_('Save zram settings'), () => {
					if (!size.reportValidity() || !priority.reportValidity())
						return;
					const values = [size.value, algorithm.value, priority.value];
					this.confirm(_('Save zram settings'), _('Save these options for the next start?'), _('Save zram settings'), () => zramSettings(...values));
				}, locked, true)
			])
		]);
	}
});
