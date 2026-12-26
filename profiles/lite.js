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
	reclaimed: 'Cache request accepted.',
	busy: 'Action in progress.',
	cache_unavailable: 'Cache control unavailable.',
	cooldown_unavailable: 'Timer unavailable.',
	traffic_busy: 'Traffic changed during the safety check. No cleanup ran.',
	system_busy: 'CPU or memory pressure. Try later.',
	io_busy: 'I/O busy. Try later.',
	reclaim_failed: 'Cache request rejected.'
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
		if (!document.getElementById('dvram-lite-style'))
			document.head.append(E('style', { id: 'dvram-lite-style' }, '__DVRAM_LITE_CSS__'));
		const root = E('div', { id: 'dvram-cleaner', class: 'dvram-lite', lang: 'en', dir: 'ltr' });
		let busy = false;
		let notice;
		const allowed = L.hasViewPermission() === true;
		const cacheType = 'Cache type';
		const reclaimLabel = 'Reclaim cache';
		const mode = E('select', { class: 'cbi-input-select', 'aria-label': cacheType }, [
			E('option', { value: 'slab' }, 'Reclaimable slab only'),
			E('option', { value: 'files' }, 'File cache only'),
			E('option', { value: 'all' }, 'File cache and reclaimable slab')
		]);

		function paint() {
			const m = data?.memory || {};
			const swap = Number.isFinite(m.SwapTotal) && Number.isFinite(m.SwapFree)
				? Math.max(0, m.SwapTotal - m.SwapFree) : null;
			const ratio = m.MemTotal > 0 && Number.isFinite(m.MemAvailable)
				? Math.min(1, Math.max(0, m.MemAvailable / m.MemTotal)) : null;
			const values = [
				['Total RAM', mib(m.MemTotal)],
				['Page cache', mib(m.Cached)],
				['Swap used / total', mib(swap, '') + ' / ' + mib(m.SwapTotal)],
				['OOM kills since boot', String(data?.counters?.oom_kill ?? '—')]
			];

			dom.content(root, [
				E('h2', {}, 'Dvram Cleaner Lite'),
				E('div', { class: 'dvram-toolbar' }, button('Refresh', () => update(), busy, 'cbi-button-reload')),
				E('section', { class: 'cbi-section dvram-card dvram-lite-memory' }, [
					E('h3', {}, 'Memory'),
					...(data?.ok ? [
						E('div', { class: 'dvram-lite-primary' }, [
							E('div', { class: 'dvram-lite-metric-heading' }, [
								E('span', {}, 'Available RAM'),
								E('strong', {}, ratio == null ? '—' : Math.round(ratio * 100) + '%')
							]),
							E('div', { class: 'dvram-lite-primary-value', dir: 'ltr' }, mib(m.MemAvailable)),
							...(ratio == null ? [] : [E('meter', { 'aria-label': 'Available RAM', min: 0,
								max: m.MemTotal, low: m.MemTotal / 10, optimum: m.MemTotal,
								value: ratio * m.MemTotal })])
						]),
						E('dl', { class: 'dvram-lite-grid' }, values.map(([label, value]) =>
							E('div', { class: 'dvram-lite-stat' }, [
								E('dt', {}, label), E('dd', { dir: 'ltr' }, value)
							]))),
						...(ratio != null && ratio < 0.1
							? [E('p', { class: 'alert-message warning' }, 'Available RAM is below 10%.')] : [])
					] : [E('p', {}, data === undefined ? 'Refresh to read memory statistics.'
						: 'Memory statistics could not be loaded.')])
				]),
				E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, 'Cache'),
					E('p', { class: 'dvram-action-note' }, ratio != null && ratio >= 0.1
						? 'Available RAM ' + Math.round(ratio * 100) + '%. Reclaim is usually unnecessary; later reads may refill cache.'
						: 'Low available RAM. Wait for idle traffic before reclaim.'),
					E('div', { class: 'dvram-controls' }, [E('label', {}, [cacheType, mode]),
						button(reclaimLabel, confirm, busy || !allowed || !data?.ok, 'cbi-button-action important')]),
					E('div', { 'aria-live': 'polite' }, notice || '')])
			]);
		}

		function confirm(event) {
			const trigger = event.currentTarget;
			ui.showModal(E('span', { lang: 'en' }, reclaimLabel), [
				E('p', { lang: 'en' }, 'Run a one-time cache reclaim? This may increase I/O.'),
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
				let snapshot;
				if (selected) {
					const result = await reclaim(selected);
					notice = result?.code === 'cooldown'
						? 'Retry in %s seconds.'.format(result.seconds)
						: messages[result?.code] || 'Unknown result. Refresh before retrying.';
					if (['traffic_busy','cooldown','io_busy','system_busy'].includes(result?.code)) snapshot = data;
					if (result?.snapshot?.ok) {
						snapshot = result.snapshot;
						notice += ' RAM: ' + mib(result.before) + ' → ' + mib(snapshot.memory.MemAvailable);
					}
				}
				data = document.hidden || !root.isConnected ? undefined : snapshot ?? await status();
			}
			catch {
				data = null;
				notice ||= 'Interrupted. Refresh before retrying.';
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
