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

function table(headings, rows, numericFrom) {
	const wide = headings.length > 2;
	return E('table', { class: 'dvram-table dvram-data-table' + (wide ? ' dvram-wide-table' : '') }, [
		E('tr', { class: 'tr table-titles' }, headings.map(v => E('th', { class: 'th', scope: 'col' }, v))),
		...rows.map(row => E('tr', { class: 'tr' }, row.map((v, i) =>
			E('td', { class: i >= numericFrom ? 'td dvram-number' : 'td', 'data-title': wide ? headings[i] : null }, v))))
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
		const output = E('div', { 'aria-live': 'polite' });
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
				].map(([label, mount]) => [label,
					mount ? `${mount.path} · ${mount.type}${mount.readonly ? ' · ' + 'Read-only' : ''}` : dash,
					...(withSizes ? [mib(mount?.totalKiB), mib(mount?.usedKiB), mib(mount?.availableKiB)] : [])]);
				dom.content(output, [
					E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, 'Storage'),
						table(['Storage', 'Mount', ...(withSizes ? ['Total', 'Used', 'Available'] : [])], storage, 2)]),
					E('section', { class: 'cbi-section dvram-card' }, [E('h3', {}, 'Resource counters'), table(['Metric', 'Value'], [
						['Available RAM', mib(data.memoryAvailableKiB)],
						['Memory stall time (10-second average)', percent(data.memoryPressure)],
						['I/O stall time (10-second average)', percent(data.ioPressure)],
						['Writable device read since boot', mib(data.io?.readKiB)],
						['Writable device written since boot', mib(data.io?.writtenKiB)]
					], 1)])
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
