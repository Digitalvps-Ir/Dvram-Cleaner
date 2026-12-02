/* SPDX-License-Identifier: GPL-2.0-only */
'use strict';
'require view';
'require rpc';
'require ui';
'require dom';

const target = 'dvram-cleaner-lite';
const status = rpc.declare({ object: target, method: 'status', reject: true });
const reclaim = rpc.declare({ object: target, method: 'reclaim', params: ['mode'], reject: true });
const messages = {
	reclaimed: _('The kernel accepted the cache reclaim request.'),
	sync_failed: _('Disk synchronization failed. The cache was kept.'),
	busy: _('Another memory action is running.'),
	cache_unavailable: _('The kernel cache control is unavailable.'),
	cooldown_unavailable: _('The cache reclaim timer is unavailable.'),
	reclaim_failed: _('The kernel rejected the cache request.')
};
const mib = n => Number.isFinite(n) ? (n / 1024).toFixed(1) + ' MiB' : '—';

function button(title, click, disabled) {
	return E('button', { type: 'button', class: 'cbi-button', click, disabled: disabled ? 'disabled' : null }, title);
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	load() {
		return document.hidden ? undefined : status().catch(() => null);
	},

	render(data) {
		const root = E('div', { id: 'dvram-cleaner' });
		let busy = false;
		let notice;
		const allowed = L.hasViewPermission() === true;
		const mode = E('select', { class: 'cbi-input-select', 'aria-label': _('Cache type') }, [
			E('option', { value: 'all' }, _('File cache and reclaimable slab')),
			E('option', { value: 'files' }, _('File cache only')),
			E('option', { value: 'slab' }, _('Reclaimable slab only'))
		]);

		function paint() {
			const m = data?.memory || {};
			const swap = Number.isFinite(m.SwapTotal) && Number.isFinite(m.SwapFree)
				? Math.max(0, m.SwapTotal - m.SwapFree) : null;
			const values = [
				[_('Available RAM'), mib(m.MemAvailable)],
				[_('Total RAM'), mib(m.MemTotal)],
				[_('Page cache'), mib(m.Cached)],
				[_('Swap used / total'), mib(swap) + ' / ' + mib(m.SwapTotal)],
				[_('OOM kills since boot'), String(data?.counters?.oom_kill ?? '—')]
			];

			dom.content(root, [
				E('h2', {}, _('Dvram Cleaner Lite')),
				data?.ok ? E('div', { class: 'table' }, values.map(([label, value]) =>
					E('div', { class: 'tr' }, [E('div', { class: 'td' }, label), E('div', { class: 'td' }, value)])))
					: E('p', {}, data === undefined ? _('Refresh to read memory statistics.')
						: _('Memory statistics could not be loaded.')),
				E('p', {}, _('Rebuilding cache may temporarily increase disk I/O.')),
				mode, ' ', button(_('Reclaim cache'), confirm, busy || !allowed || !data?.ok), ' ',
				button(_('Refresh'), () => update(), busy),
				E('div', { 'aria-live': 'polite' }, notice || '')
			]);
		}

		function confirm() {
			ui.showModal(_('Reclaim cache'), [
				E('p', {}, _('Run a one-time cache reclaim?')),
				button(_('Cancel'), () => ui.hideModal()), ' ',
				button(_('Reclaim cache'), () => {
					ui.hideModal();
					return update(mode.value);
				})
			]);
		}

		async function update(selected) {
			if (busy || document.hidden || !root.isConnected || (selected && !allowed))
				return;
			busy = true;
			notice = '';
			root.setAttribute('aria-busy', 'true');
			for (const control of root.querySelectorAll('button:not(:disabled)'))
				control.disabled = true;
			try {
				if (selected) {
					const result = await reclaim(selected);
					notice = result?.code === 'cooldown'
						? _('Please wait %s seconds before reclaiming cache again.').format(result.seconds)
						: messages[result?.code] || _('The result could not be verified. Check the current state before retrying.');
				}
				data = document.hidden || !root.isConnected ? undefined : await status();
			}
			catch {
				data = null;
				notice ||= _('The request was interrupted. Check the current state before retrying.');
			}
			busy = false;
			root.removeAttribute('aria-busy');
			if (root.isConnected)
				paint();
		}

		paint();
		return root;
	}
});
