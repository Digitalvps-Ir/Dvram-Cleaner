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
	reclaimed: 'The kernel accepted the cache reclaim request.',
	sync_failed: 'Disk synchronization failed. The cache was kept.',
	busy: 'Another memory action is running.',
	cache_unavailable: 'The kernel cache control is unavailable.',
	cooldown_unavailable: 'The cache reclaim timer is unavailable.',
	reclaim_failed: 'The kernel rejected the cache request.'
};
const mib = (n, unit = ' MiB') => Number.isFinite(n) ? (n / 1024).toFixed(1) + unit : '—';

function button(title, click, disabled, variant = '') {
	return E('button', { type: 'button', class: 'cbi-button ' + variant,
		click, disabled: disabled || null }, title);
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	load() {
		return document.hidden ? undefined : status().catch(() => null);
	},

	render(data) {
		document.head.append(E('style', {}, '__DVRAM_LITE_CSS__'));
		const root = E('div', { id: 'dvram-cleaner', class: 'dvram-lite', lang: 'en', dir: 'ltr' });
		let busy = false;
		let notice;
		const allowed = L.hasViewPermission() === true;
		const cacheType = 'Cache type';
		const reclaimLabel = 'Reclaim cache';
		const mode = E('select', { class: 'cbi-input-select', 'aria-label': cacheType }, [
			E('option', { value: 'all' }, 'File cache and reclaimable slab'),
			E('option', { value: 'files' }, 'File cache only'),
			E('option', { value: 'slab' }, 'Reclaimable slab only')
		]);

		function paint() {
			const m = data?.memory || {};
			const swap = Number.isFinite(m.SwapTotal) && Number.isFinite(m.SwapFree)
				? Math.max(0, m.SwapTotal - m.SwapFree) : null;
			const values = [
				['Available RAM', mib(m.MemAvailable)],
				['Total RAM', mib(m.MemTotal)],
				['Page cache', mib(m.Cached)],
				['Swap used / total', mib(swap, '') + ' / ' + mib(m.SwapTotal)],
				['OOM kills since boot', String(data?.counters?.oom_kill ?? '—')]
			];

			dom.content(root, [
				E('h2', {}, 'Dvram Cleaner Lite'),
				E('div', {}, button('Refresh', () => update(), busy, 'cbi-button-reload')),
				E('section', { class: 'cbi-section' }, [E('h3', {}, 'Memory'),
					data?.ok ? E('table', {}, values.map(([label, value]) =>
						E('tr', {}, [E('th', { scope: 'row' }, label), E('td', { dir: 'ltr' }, value)])))
						: E('p', {}, data === undefined ? 'Refresh to read memory statistics.'
							: 'Memory statistics could not be loaded.')]),
				E('section', { class: 'cbi-section' }, [E('h3', {}, 'Cache'),
					E('p', { class: 'cbi-section-descr' }, 'Rebuilding cache may temporarily increase disk I/O.'),
					E('div', { class: 'dvram-controls' }, [E('label', {}, [cacheType, mode]),
						button(reclaimLabel, confirm, busy || !allowed || !data?.ok, 'cbi-button-action important')]),
					E('div', { 'aria-live': 'polite' }, notice || '')])
			]);
		}

		function confirm(event) {
			const trigger = event.currentTarget;
			ui.showModal(E('span', { lang: 'en' }, reclaimLabel), [
				E('p', { lang: 'en' }, 'Run a one-time cache reclaim? File cache modes synchronize pending writes first.'),
				E('div', { class: 'button-row', lang: 'en' }, [
					button('Cancel', () => { ui.hideModal(); trigger.focus(); }),
					button(reclaimLabel, () => {
						ui.hideModal();
						return update(mode.value);
					}, false, 'cbi-button-negative important')
				])
			], 'dvram-modal');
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
						? 'Please wait %s seconds before reclaiming cache again.'.format(result.seconds)
						: messages[result?.code] || 'The result could not be verified. Check the current state before retrying.';
				}
				data = document.hidden || !root.isConnected ? undefined : await status();
			}
			catch {
				data = null;
				notice ||= 'The request was interrupted. Check the current state before retrying.';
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
