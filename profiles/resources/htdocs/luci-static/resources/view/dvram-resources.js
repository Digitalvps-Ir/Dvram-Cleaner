/* SPDX-License-Identifier: GPL-2.0-only */
'use strict';
'require view';
'require rpc';
'require dom';

const snapshot = rpc.declare({ object: 'dvram-resources', method: 'status', reject: true });
const quick = rpc.declare({ object: 'dvram-resources', method: 'status_quick', reject: true });
const dash = '—';
const mib = value => Number.isFinite(value) ? (value / 1024).toFixed(2) + ' MiB' : dash;
const percent = value => Number.isFinite(value) ? value.toFixed(2) + '%' : dash;

function metrics(rows, className = '') {
	return E('dl', { class: ('dvram-metrics ' + className).trim() }, rows.map(([name, value]) => {
		const text = String(value ?? dash);
		return E('div', { class: 'dvram-stat' }, [
			E('dt', {}, name), E('dd', { dir: /^[-\d]/.test(text) ? 'ltr' : 'auto' }, text)
		]);
	}));
}

function storageCard(label, mount, withSizes) {
	const total = mount?.totalKiB;
	const used = mount?.usedKiB;
	const hasUsage = withSizes && Number.isFinite(total) && total > 0 && Number.isFinite(used);
	const sizeMetrics = withSizes ? metrics([
		['Total', mib(total)], ['Used', mib(used)], ['Available', mib(mount?.availableKiB)]
	], 'dvram-storage-metrics') : null;
	return E('article', { class: 'dvram-storage-item' }, [
		E('header', { class: 'dvram-storage-heading' }, [
			E('h4', {}, label),
			...(mount?.readonly ? [E('span', { class: 'dvram-storage-badge' }, 'Read-only')] : [])
		]),
		E('p', { class: 'dvram-storage-path', dir: 'ltr' }, mount ? `${mount.path} · ${mount.type}` : dash),
		...(hasUsage ? [E('meter', { 'aria-label': label + ' used', min: 0, max: total, value: Math.min(used, total) })] : []),
		...(sizeMetrics ? [sizeMetrics] : [])
	]);
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	render() {
		if (!document.getElementById('dvram-resources-style')) {
			document.head.append(E('link', { id: 'dvram-resources-style', rel: 'stylesheet',
				href: L.resource('dvram-resources/layout.css') }));
		}
		const output = E('div', { class: 'dvram-results', 'aria-live': 'polite' }, E('div', { class: 'dvram-empty' }, [
			E('strong', {}, 'No snapshot loaded'),
			E('p', {}, 'Choose a read to load current resource statistics. Dvram does not poll in the background.')
		]));
		const read = button('Read resources', false);
		const storageRead = button('Read storage sizes', true);
		function button(label, withSizes) {
			return E('button', { type: 'button', class: withSizes ? 'cbi-button' : 'cbi-button cbi-button-action important',
				click: () => load(withSizes) }, label);
		}
		async function load(withSizes) {
			if (document.hidden || !output.isConnected || read.disabled)
				return;
			read.disabled = storageRead.disabled = true;
			try {
				const data = await (withSizes ? snapshot() : quick());
				if (!output.isConnected)
					return;
				if (!data?.ok)
					throw new Error('snapshot unavailable');
				const storage = [
					['Writable storage', data.volumes.writable],
					['Temporary files', data.volumes.temporary],
					['Firmware', data.volumes.firmware]
				];
				dom.content(output, [
					E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, 'Storage'),
						E('div', { class: 'dvram-storage-grid' }, storage.map(([label, mount]) => storageCard(label, mount, withSizes)))]),
					E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, 'Resource counters'), metrics([
						['Available RAM', mib(data.memoryAvailableKiB)],
						['Memory stall time (10-second average)', percent(data.memoryPressure)],
						['I/O stall time (10-second average)', percent(data.ioPressure)],
						['Writable device read since boot', mib(data.io?.readKiB)],
						['Writable device written since boot', mib(data.io?.writtenKiB)]
					], 'dvram-resource-metrics')])
				]);
			}
			catch {
				if (output.isConnected)
					dom.content(output, E('p', {}, 'Resource statistics could not be loaded.'));
			}
			finally {
				read.disabled = storageRead.disabled = false;
			}
		}
		return E('div', { id: 'dvram-resources', class: 'dvram-shell', lang: 'en', dir: 'ltr' }, [
			E('h2', {}, 'Dvram Resources'),
			E('div', { class: 'dvram-toolbar dvram-controls' }, [read, storageRead]), output]);
	}
});
