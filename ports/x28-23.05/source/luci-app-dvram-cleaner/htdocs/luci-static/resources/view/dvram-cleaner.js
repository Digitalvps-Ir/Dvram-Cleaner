/* SPDX-License-Identifier: GPL-2.0-only */
'use strict';
'require view';
'require rpc';
'require ui';
'require dom';

if (window.Carbon && !document.querySelector('.cb-sidebar a[href$="/admin/services/dvram-cleaner"]')) {
	ui.menu.flushCache();
	ui.menu.menu = null;
	ui.menu.load().then(tree => L.require('menu-carbon').then(menu => menu.render(tree))).catch(() => {});
}

function method(name, ...params) {
	return rpc.declare({ object: 'dvram-cleaner', method: name, params, reject: true });
}

const status = method('status_devices');
const statusSettings = method('status_settings');
const summary = method('status_overview');
const memorySummary = method('status_summary');
const check = method('check');
const traffic = method('traffic');
const reclaim = method('reclaim', 'mode');
const control = method('zram_action', 'action');
const settings = method('zram_settings', 'size', 'algorithm', 'priority');

const messages = {
	swap_empty: 'Swap is empty. Compaction skipped.',
	compact_cooldown: 'Wait 15 seconds between compaction requests.',
	proc_unavailable: 'RAM data unavailable.',
	invalid_request: 'Invalid request.',
	invalid_mode: 'Invalid cache type.',
	cache_unavailable: 'Cache control unavailable.',
	cooldown_unavailable: 'Timer unavailable.',
	traffic_busy: 'Traffic changed during the safety check. No action ran.',
	thermal_busy: 'SoC at 85°C or above, or sensor unavailable. Try later.',
	system_busy: 'CPU/RAM busy. Try later.',
	io_busy: 'I/O busy. Try later.',
	lock_failed: 'Lock unavailable.',
	busy: 'Action in progress.',
	reclaim_failed: 'Cache request rejected.',
	reclaimed: 'Cache request accepted.',
	zram_missing: 'Install the official zram-swap package.',
	zram_inactive: 'Start zram first.',
	zram_other_active: 'Other zram active.',
	swap_in_use: 'Swap in use. Stop blocked.',
	already_active: 'Already active.',
	already_stopped: 'Already stopped.',
	zram_state_unavailable: 'Cannot check zram0. Start blocked.',
	zram_device_in_use: 'zram0 configured. Start blocked.',
	invalid_action: 'Invalid action.',
	zram_action_failed: 'Check System Log for zram errors.',
	zram_state_unknown: 'Swap unknown. Refresh.',
	zram_start_incomplete: 'zram0 start and reset failed.',
	zram_stop_incomplete: 'Swap stopped. Reset failed.',
	zram_start: 'zram started.',
	zram_stop: 'zram stopped.',
	zram_compact: 'Compaction complete.',
	zram_enable: 'Boot enabled.',
	zram_disable: 'Boot disabled.',
	invalid_size: 'Max size: twice RAM in MiB.',
	invalid_priority: 'Priority 0–32767 or blank.',
	invalid_algorithm: 'Unsupported algorithm.',
	pending_settings: 'Pending System changes.',
	settings_failed: 'Save failed. Check settings.',
	settings_saved: 'Saved for next start.'
};

const unavailable = '—';
const mib = (n, divisor = 1024, unit = ' MiB') => Number.isFinite(n)
	? unit === ' MiB' && n !== 0 && Math.abs(n / divisor) < 0.1
		? (n / divisor * 1024).toFixed(1) + ' KiB'
		: (n / divisor).toFixed(1).replace(/^-0\.0$/, '0.0') + unit : unavailable;

const tips = {
	'Available RAM': 'Usable without swap.',
	'Page cache': 'Cached file data.',
	'Reclaimable slab': 'Reusable kernel cache.',
	'OOM kills': 'Low-memory kills.',
	'Compressed swap': 'Trades CPU for RAM.',
	'Logical capacity': 'Uncompressed size limit.',
	'RAM allocated': 'Compressed data plus overhead.',
	'Estimated memory saved': 'Original minus allocated RAM.',
	'Capacity (MiB)': 'Blank for automatic size.',
	'Compression ratio': 'Original / compressed.',
	'Allocator overhead': 'Allocated − compressed.',
	'Allocator efficiency': 'Compressed size / allocated RAM.',
	'Same pages': 'Repeated-value pages.',
	'Pages compacted': 'Pages freed by compaction.',
	'Free or discarded pages': 'Released swap slots.',
	'Memory limit': 'zram allocation cap.',
	'Swap priority': 'Higher values go first.',
	'Manual cache reclaim': 'Kernel decides how much.'
};
const hints = {
	slab: 'Kernel metadata only. File cache stays in use.',
	files: 'Clean file data. May raise I/O.',
	all: 'Both. Keeps pending writes.'
};

function explain(name) {
	return tips[name] || name === 'Cache type' ? [name, E('button', { type: 'button', class: 'dvram-info',
		'aria-label': 'About ' + name, 'aria-expanded': 'false', 'data-tip': name }, 'i')] : name;
}

function field(name, input) {
	input.setAttribute('aria-label', name);
	return E('div', { class: 'dvram-field' }, [E('span', {}, explain(name)), input]);
}

function table(rows) {
	return E('table', { class: 'dvram-table' }, rows.map(([name, value]) => {
		const text = String(value ?? unavailable);
		return E('tr', { class: 'tr' }, [
			E('th', { class: 'td', scope: 'row' }, explain(name)),
			E('td', { class: 'td', dir: /^[-\d]/.test(text) ? 'ltr' : 'auto' }, text)
		]);
	}));
}

function metricGrid(rows, className = '') {
	return E('dl', { class: ('dvram-metrics ' + className).trim() }, rows.map(([name, value, highlight]) => {
		const text = String(value ?? unavailable);
		return E('div', { class: 'dvram-stat' + (highlight ? ' dvram-stat-primary' : '') }, [
			E('dt', {}, explain(name)), E('dd', { dir: /^[-\d]/.test(text) ? 'ltr' : 'auto' }, text)
		]);
	}));
}

function button(label, click, disabled, variant = '') {
	return E('button', { type: 'button', class: ('cbi-button ' + variant).trim(),
		disabled: disabled ? 'disabled' : null, click }, label);
}

function section(title, children) {
	return E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, explain(title)), ...children]);
}

function details(title, children) {
	return E('details', { class: 'dvram-details' }, [E('summary', {}, title), ...children]);
}

function deviceDetails(title, rows) {
	const panel = details(title, []);
	panel.addEventListener('toggle', () => {
		if (panel.open && rows) {
			panel.appendChild(table(rows));
			rows = null;
		}
	});
	return panel;
}

function buttons(children) {
	return E('div', { class: 'dvram-controls' }, children);
}

function facts(total, rows) {
	return E('dl', { class: 'dvram-facts' }, rows.map(([name, value]) => E('div', {}, [
		E('dt', {}, explain(name)), E('dd', {}, mib(value)),
		...(Number.isFinite(value) && total > 0 ? [E('meter', { 'aria-label': name + ' share of RAM',
			min: 0, max: total, value })] : [])
	])));
}

function overview({ memory: m, counters }) {
	const percent = m.MemTotal > 0 && Number.isFinite(m.MemAvailable)
		? Math.min(100, Math.max(0, 100 * m.MemAvailable / m.MemTotal)) : null;
	const used = Number.isFinite(m.SwapTotal) && Number.isFinite(m.SwapFree)
		? Math.max(0, m.SwapTotal - m.SwapFree) : null;
	const inactive = m.SwapTotal === 0;
	return E('div', { class: 'dvram-overview' }, [
		E('section', { class: 'dvram-summary' }, [
			E('div', { class: 'dvram-reading' }, [
				...(percent == null ? [] : [E('span', { class: 'dvram-gauge',
					style: '--dv-pct:' + percent + '%', role: 'img', 'aria-label': Math.round(percent) + '% available' },
					E('b', {}, Math.round(percent) + '%'))]),
				E('div', {}, [E('h3', {}, explain('Available RAM')), E('strong', {}, mib(m.MemAvailable)),
					E('small', {}, 'of ' + mib(m.MemTotal) + ' total')])
			]),
			facts(m.MemTotal, [['Free RAM', m.MemFree], ['Page cache', m.Cached], ['Reclaimable slab', m.SReclaimable]])
		]),
		...(percent != null && percent < 10 ? [E('p', { class: 'alert-message warning' },
			'Available RAM is below 10%.')] : []),
		E('section', { class: 'dvram-swap' }, [
			E('h3', {}, explain('Swap used / total')),
			E('span', { class: inactive ? 'dvram-state' : '' }, inactive ? 'Inactive' : mib(used, 1024, '') + ' / ' + mib(m.SwapTotal)),
			...(used != null && m.SwapTotal > 0 ? [E('meter', { 'aria-label': 'Swap used', min: 0,
				max: m.SwapTotal, value: used })] : [])
		]),
		...(counters?.oom_kill > 0 ? [E('p', { class: 'alert-message warning' },
			'OOM kills at last Memory check · ' + counters.oom_kill)] : []),
		E('p', { class: 'dvram-caption' }, 'Open Memory for swap and OOM counters.')
	]);
}

function memoryDetails({ memory: m, counters: c = {} }) {
	return E('div', { class: 'dvram-pair' }, [
		section('Memory details', [facts(m.MemTotal, [
			['Free RAM', m.MemFree], ['Page cache', m.Cached], ['Reclaimable slab', m.SReclaimable],
			['Dirty data', m.Dirty]
		])]),
		section('Since boot', [metricGrid([
			['Pages swapped in', c.pswpin], ['Pages swapped out', c.pswpout],
			['Movable stalls', c.allocstall_movable], ['Direct scans (pages)', c.pgscan_direct],
			['OOM kills', c.oom_kill, c.oom_kill > 0]
		])])
	]);
}

function device(d) {
	const size = n => mib(n, 1048576);
	const validCompression = Number.isFinite(d.original) && d.compressed > 0;
	const validAllocation = Number.isFinite(d.allocated) && Number.isFinite(d.compressed) && d.allocated >= d.compressed;
	const swap = d.active == null ? null : d.swapUsedKiB;
	const state = d.active == null ? 'Unknown' : d.active ? 'Active' : 'Inactive';
	const stateClass = d.active == null ? 'unknown' : d.active ? 'active' : 'inactive';
	return E('section', { class: 'cbi-section dvram-card dvram-device' }, [
		E('header', { class: 'dvram-device-heading' }, [
			E('h3', {}, E('bdi', {}, d.name)),
			E('span', { class: 'dvram-state dvram-state-' + stateClass }, state)
		]),
		metricGrid([
			['Logical capacity', size(d.capacity)],
			['Swap used', mib(swap)],
			['RAM allocated', size(d.allocated)],
			['Estimated memory saved', size(d.original == null || d.allocated == null ? null : d.original - d.allocated), true]
		], 'dvram-device-metrics'),
		...(d.capacity > 0 && swap != null ? [E('meter', { min: 0, max: d.capacity / 1024,
			value: swap, 'aria-label': d.name + ' swap used' })] : []),
		deviceDetails('Device details', [
			['Original data', size(d.original)],
			['Compressed data', size(d.compressed)],
			['Peak allocation', size(d.peak)],
			['Algorithm', d.algorithm || unavailable],
			['Swap priority', d.active ? d.priority : unavailable]
		]),
		deviceDetails('Compression details', [
			['Compression ratio', validCompression ? (d.original / d.compressed).toFixed(2) + '×' : unavailable],
			['Allocator overhead', size(validAllocation ? d.allocated - d.compressed : null)],
			['Allocator efficiency', validAllocation && d.allocated > 0 ? Math.round(100 * d.compressed / d.allocated) + '%' : unavailable],
			['Memory limit', d.limit === 0 ? 'Unlimited' : size(d.limit)],
			['Same pages', d.samePages],
			['Pages compacted', d.compactedPages],
			['Free or discarded pages', d.freedPages]
		])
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
		this.dashboardTime = Date.now();
		this.dashboardPrevious = this.dashboardSignal = this.dashboardNet = this.dashboardDelta = null;
		this.dashboardCounters = state?.counters;
		this.dashboardNext = state?.ok ? { overview: performance.now() + 3000 } : {};
		this.dashboardZramOpen = false;
		this.dashboardAllowed = L.hasViewPermission() === true;
		this.dashboardSelected = 0;
		this.dashboardDraft = null;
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
		this.dashboardRefresh = button('Refresh', () => this.dashboardUpdate(null, 'refresh'), false, 'cbi-button-reload');
		this.dashboardStamp = E('div', { class: 'dvram-time', 'aria-live': 'polite' });
		this.dashboardMode = null;
		this.dashboardRoot = E('div', { id: 'dvram-cleaner', class: 'dvram-shell', lang: 'en', dir: 'ltr'
		}, [E('h2', {}, 'Dvram Cleaner'),
			E('div', { class: 'dvram-toolbar' }, [this.dashboardTabs, this.dashboardRefresh]),
			this.dashboardStamp, this.dashboardFeedback, this.dashboardEmpty,
			...this.dashboardItems.map(item => item.panel)]);
		const root = this.dashboardRoot;
		let active;
		const close = () => {
			if (!active) return;
			active.setAttribute('aria-expanded', 'false');
			active = null;
			root.querySelector('.dvram-help')?.remove();
		};
		this.dashboardCloseHelp = close;
		root.addEventListener('click', event => {
			const target = event.target;
			if (target.closest('.dvram-help') || target.matches('select, option'))
				return;
			const name = target.dataset?.tip;
			if (!active && !name) return;
			const show = name && target.getAttribute('aria-expanded') === 'false';
			close();
			if (!show)
				return;
			const text = name === 'Cache type' ? hints[this.dashboardMode.value] : tips[name];
			const note = E('div', { class: 'dvram-help', role: 'status' }, text);
			active = target;
			target.setAttribute('aria-expanded', 'true');
			const parent = target.closest('.dvram-field, .dvram-facts > div, th, .dvram-swap');
			if (target.closest('.dvram-settings'))
				target.closest('.dvram-settings').append(note);
			else if (parent)
				parent.append(note);
			else
				(target.closest('.dvram-metrics, .dvram-reading') || target.parentElement).after(note);
		});
		root.addEventListener('keydown', event => {
			if (event.key === 'Escape') close();
		});
		root.addEventListener('change', event => {
			if (event.target === this.dashboardMode) {
				const note = event.target.parentElement.querySelector('.dvram-help');
				if (note) note.textContent = hints[event.target.value];
			}
		});
		this.dashboardPaint();
		return root;
	},

	dashboardPaint() {
		const ready = !!this.dashboardState?.ok;
		this.dashboardRefresh.disabled = !!this.dashboardBusy;
		this.dashboardStamp.textContent = ready ? 'Updated ' + new Date(this.dashboardTime).toLocaleTimeString('en-GB') +
			(Number.isFinite(this.dashboardDelta) ? ' · Available Δ ' + (this.dashboardDelta > 0 ? '+' : '') + mib(this.dashboardDelta) : '') : '';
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
		this.dashboardCloseHelp();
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
		if (this.dashboardBusy || this.dashboardSelected === index)
			return;
		this.dashboardSelected = index;
		this.dashboardZramOpen = false;
		this.dashboardPaintPanel();
		if (index === 1 && !this.dashboardState?.counters)
			return this.dashboardUpdate();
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

	async dashboardUpdate(action, read) {
		if (this.dashboardBusy || document.hidden || !this.dashboardRoot.isConnected || (action && !this.dashboardAllowed))
			return;
		if (read) {
			// Overview, Cache and closed zram all request the same summary.
			const now = performance.now(), key = read !== 'refresh' ? read :
				this.dashboardZramOpen ? 'devices' : this.dashboardSelected === 1 ? 'memory' : 'overview';
			this.dashboardNext ??= {};
			if (now < this.dashboardNext[key]) {
				if (this.dashboardStamp) this.dashboardStamp.textContent = 'Last ' + new Date(this.dashboardTime).toLocaleTimeString('en-GB') + ' · Retry in ' + Math.ceil((this.dashboardNext[key] - now) / 1000) + ' s';
				return;
			}
			this.dashboardNext[key] = now + 3000;
		}
		this.dashboardBusy = true;
		this.dashboardNotice = null;
		this.dashboardRoot.setAttribute('aria-busy', 'true');
		for (const control of this.dashboardRoot.querySelectorAll('button:not([role="tab"]):not(:disabled)'))
			control.disabled = true;
		let snapshot;
		if (action) {
			try {
				const result = await action();
				let text = result?.code === 'cooldown'
					? 'Retry in %s seconds.'.format(result.seconds)
					: messages[result?.code] || 'Unknown result. Refresh before retrying.';
				if (['traffic_busy','cooldown','compact_cooldown','swap_empty','io_busy','system_busy','thermal_busy'].includes(result?.code)) snapshot = this.dashboardState;
				if (result?.ok && result.code === 'settings_saved') snapshot = this.dashboardState;
				if (result?.ok && ['zram_enable','zram_disable'].includes(result.code) && this.dashboardState?.zram) {
					this.dashboardState.zram.boot = result.code === 'zram_enable';
					snapshot = this.dashboardState;
				}
				if (result?.code === 'reclaimed' && result.snapshot?.ok) {
					snapshot = result.snapshot;
					text += ' Available RAM: ' + mib(result.before) + ' → ' + mib(snapshot.memory.MemAvailable);
					this.dashboardLast = snapshot.memory;
				}
				this.dashboardNotice = { ok: result?.ok === true, text };
			}
			catch {
				this.dashboardNotice = { ok: false, text: 'Interrupted. Refresh before retrying.' };
			}
		}
		try {
			const old = this.dashboardState;
			const next = document.hidden || !this.dashboardRoot.isConnected ? undefined :
				snapshot ?? await (read === 'traffic' ? traffic() : read === 'check' ? check() :
					this.dashboardZramOpen ? status() : this.dashboardSelected === 1 ? memorySummary() : summary());
			if (next?.ok && next !== old) {
				this.dashboardTime = Date.now();
				// Rich results already contain current memory. Never repeat a lighter read.
				const until = performance.now() + 3000;
				this.dashboardNext ??= {};
				this.dashboardNext.overview = until;
				if (next.counters) this.dashboardNext.memory = until;
				if ('memoryPSI' in next) this.dashboardNext.check = until;
				this.dashboardDelta = next.memory?.MemAvailable - old?.memory?.MemAvailable;
				if (read === 'traffic') {
					this.dashboardPrevious = this.dashboardNet;
					this.dashboardNet = { wan: next.wan, lan: next.lan, time: this.dashboardTime };
				}
				if (next.counters) {
					const prev = this.dashboardCounters;
					this.dashboardSignal = ['oom_kill','pgscan_direct','allocstall_movable','pswpout','pswpin'].find(k => Number.isFinite(prev?.[k]) && next.counters[k] > prev[k]);
					this.dashboardCounters = next.counters;
				}
			}
			this.dashboardState = next;
		}
		catch {
			this.dashboardState = null;
			if (!this.dashboardNotice)
				this.dashboardNotice = { ok: false, text: 'Could not refresh memory statistics.' };
		}
		if (!this.dashboardState?.ok) this.dashboardNext = {};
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
			['slab', 'Reclaimable slab only'],
			['files', 'File cache only'],
			['all', 'File cache and reclaimable slab']
		], 'Cache type');
		const { memory: m, memoryPSI, ioPSI } = this.dashboardState;
		const last = this.dashboardLast;
		const clean = Math.max(0, m.Cached - m.Shmem - m.Dirty);
		const availablePct = m.MemTotal > 0 && Number.isFinite(m.MemAvailable)
			? Math.floor(100 * m.MemAvailable / m.MemTotal) : null;
		const caption = [];
		if (last && m !== last)
			caption.push('Cache Δ since reclaim: ' + mib(m.Cached - last.Cached));
		const checked = 'memoryPSI' in this.dashboardState;
		if (checked) {
			caption.push(memoryPSI == null && ioPSI == null ? 'PSI unavailable. Using RAM and swap counters.' :
				'10s PSI (%) · RAM ' + (memoryPSI ?? unavailable) + ' · I/O ' + (ioPSI ?? unavailable));
			if (this.dashboardSignal)
				caption.push(this.dashboardSignal === 'oom_kill' ? 'New OOM kill.' :
					this.dashboardSignal === 'pgscan_direct' ? 'Kernel scanned pages for direct reclaim.' :
					this.dashboardSignal === 'allocstall_movable' ? 'Kernel allocation stalls increased.' : 'Swap activity since last counter sample.');
		}
		const net = this.dashboardNet, prev = this.dashboardPrevious;
		if (net) {
			const seconds = prev && (net.time - prev.time) / 1000;
			const values = ['wan','lan'].map(k => k.toUpperCase() + ' ' + (net[k] == null ? unavailable :
				seconds > 0 && net[k] >= prev[k] ? mib(net[k] - prev[k], 1048576) : 'baseline'));
			caption.push(new Date(net.time).toLocaleTimeString('en-GB') + ' · ' + values.join(' · ') +
				(seconds > 0 ? ' / ' + seconds.toFixed(1) + ' s' : ' · Sample again for changes.'));
		}
		return E('div', { class: 'dvram-pair' }, [
			section('Cache snapshot', [
				facts(m.MemTotal, [['Page cache', m.Cached], ['Reclaimable slab', m.SReclaimable], ['Dirty data', m.Dirty]]),
				E('p', { class: 'dvram-caption' }, 'Clean cache estimate: ' + mib(clean) + '. Slab excluded.'),
				buttons([button('Advanced check', () => this.dashboardUpdate(null, 'check')),
					button('Sample traffic', () => this.dashboardUpdate(null, 'traffic'))]),
				E('small', {}, 'Check reads memory counters. Traffic reads WAN and LAN separately and may briefly raise CPU use.'),
				...caption.map(t => E('p', { class: 'dvram-caption' }, t))
			]),
			section('Manual cache reclaim', [
				field('Cache type', mode),
				E('p', { class: 'dvram-action-note' }, ioPSI > 0 ? 'I/O busy. Try later.' :
					availablePct != null && availablePct >= 10 && memoryPSI === 0
						? 'Available RAM ' + availablePct + '%. Reclaim is usually unnecessary; later reads may refill cache.'
						: availablePct != null && availablePct < 10
							? 'Low available RAM. Wait for idle traffic before reclaim.'
							: memoryPSI > 0 ? 'Memory pressure detected. Wait for the system to settle.'
								: checked ? 'Available RAM ' + (availablePct ?? unavailable) + '%. This is not a pressure reading.' : 'Refresh reads RAM only. Reclaim may increase I/O.'),
				this.dashboardAction('Reclaim cache', 'Run a one-time cache reclaim? This may increase I/O.',
					() => reclaim(mode.value), ioPSI > 0, 'cbi-button-action important', 'cbi-button-negative important')
			])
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
			return section('Compressed swap', [E('div', { class: 'dvram-status' }, [
				E('span', {}, 'Devices and settings'), toggle
			])]);
		const devices = z.devices || [];
		const cards = devices.map(device);
		if (!z.installed)
			return section('Compressed swap', [E('div', { class: 'dvram-status' }, [
				E('span', {}, messages.zram_missing), toggle
			]), ...cards]);

		const target = devices.find(d => d.name === 'zram0');
		const active = target?.active === true;
		const unknown = target?.active == null;
		const used = active && target.swapUsedKiB > 0;
		const empty = active && target.swapUsedKiB === 0;
		const controls = [
			['start', 'Start zram', 'Start compressed RAM swap on zram0 now?',
				unknown || target.capacity > 0 || devices.some(d => d.active)],
			['stop', 'Stop empty zram', 'Stop empty zram0?', !active || used],
			['compact', 'Compact zram', 'Compact zram0? CPU may spike.', !active || empty],
			[z.boot ? 'disable' : 'enable', z.boot ? 'Disable at boot' : 'Enable at boot',
				'Change whether zram starts during boot?', false]
		];

		return [section('Compressed swap', [
			E('div', { class: 'dvram-status' }, [E('span', {
				class: 'dvram-state' + (z.boot ? ' dvram-state-active' : '')
			}, z.boot ? 'Starts at boot' : 'Starts on demand'), toggle]),
			buttons(controls.map(([command, label, description, disabled]) =>
				this.dashboardAction(label, description, command === 'compact' ? method('compact') : () => control(command), disabled,
					command === 'start' ? 'cbi-button-action important' : ''))),
			...(used ? [E('p', { class: 'alert-message notice' }, 'Empty swap before stopping.')] : []),
			...(empty ? [E('p', { class: 'dvram-action-note' }, 'Swap is empty. Compaction is unlikely to free RAM.')] : [])
		]), ...cards, E('section', { class: 'cbi-section dvram-card' }, this.dashboardZramSettings(z, target))];
	},

	dashboardZramSettings(z, target) {
		const body = E('div');
		const panel = details('Settings for next start', [body]);
		let loaded = false;
		let loading = false;
		const paint = values => {
			const draft = this.dashboardDraft;
			const baseline = { size: values.size ?? '', algorithm: values.algorithm ?? '', priority: values.priority ?? '' };
			if (draft?.dirty) values = draft.values;
			const choices = new Set((target?.algorithms ?? 'lzo').replace(/[\[\]]/g, '').split(/\s+/).filter(Boolean));
			if (values.algorithm) choices.add(values.algorithm);
			const number = (value, placeholder, min, max) => E('input', {
				class: 'cbi-input-text', type: 'number', step: '1', min, max, placeholder, value
			});
			const size = number(values.size, 'Automatic', 1, Math.floor(this.dashboardState.memory.MemTotal / 512));
			const priority = number(values.priority, '100', 0, 32767);
			const algorithm = options([['', 'Default (LZO)'], ...Array.from(choices, name => [name, name])]);
			algorithm.value = values.algorithm || '';
			const note = E('p', {}, draft?.dirty ? 'Unsaved changes retained in this page.' : 'Active swap stays unchanged.');
			const updateDraft = () => {
				const current = { size: size.value, algorithm: algorithm.value, priority: priority.value };
				const initial = this.dashboardDraft?.baseline ?? baseline;
				const dirty = Object.keys(initial).some(key => current[key] !== initial[key]);
				this.dashboardDraft = { values: current, baseline: initial, dirty };
				note.textContent = dirty ? 'Unsaved changes retained in this page.' : 'Active swap stays unchanged.';
			};
			for (const input of [size, algorithm, priority]) {
				input.addEventListener('input', updateDraft);
				input.addEventListener('change', updateDraft);
			}
			const save = this.dashboardAction('Save zram settings', 'Save for next start?',
				async () => {
					const result = await settings(size.value, algorithm.value, priority.value);
					if (result?.ok) {
						Object.assign(z, { size: size.value, algorithm: algorithm.value, priority: priority.value });
						this.dashboardDraft = null;
					}
					return result;
				}, false, 'cbi-button-save important');
			save.addEventListener('click', event => {
				if (!size.reportValidity() || !priority.reportValidity())
					event.stopImmediatePropagation();
			}, true);
			dom.content(body, [note,
				E('div', { class: 'dvram-settings' }, [field('Capacity (MiB)', size),
					field('Compression algorithm', algorithm), field('Priority', priority), save])]);
		};
		panel.addEventListener('toggle', async () => {
			if (!panel.open || loaded || loading) return;
			if (z.size != null) { paint(z); loaded = true; return; }
			loading = true;
			body.textContent = 'Loading settings…';
			try {
				const response = await statusSettings();
				loading = false;
				if (!panel.isConnected || !panel.open) return;
				if (!response?.ok || !response.settings) throw new Error('settings unavailable');
				Object.assign(z, response.settings);
				paint(z);
				loaded = true;
			}
			catch { loading = false; if (panel.isConnected) body.textContent = 'Settings unavailable. Close and reopen to retry.'; }
		});
		if (this.dashboardDraft?.dirty) panel.open = true;
		return panel;
	}
});
