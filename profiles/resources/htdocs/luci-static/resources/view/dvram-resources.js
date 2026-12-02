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

function table(headings, rows) {
	return E('table', { class: 'table' }, [
		E('tr', { class: 'tr table-titles' }, headings.map(v => E('th', { class: 'th' }, v))),
		...rows.map(row => E('tr', { class: 'tr' }, row.map((v, i) =>
			E('td', { class: 'td', 'data-title': headings[i] }, v))))
	]);
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	render() {
		const output = E('div', { 'aria-live': 'polite' });
		const read = button(_('Read resources'), false);
		const storageRead = button(_('Read storage sizes'), true);
		function button(label, withSizes) {
			return E('button', { type: 'button', class: 'cbi-button', click: () => load(withSizes) }, label);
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
					[_('Writable storage'), data.volumes.writable],
					[_('Temporary files'), data.volumes.temporary],
					[_('Firmware'), data.volumes.firmware]
				].map(([label, mount]) => [label,
					mount ? `${mount.path} · ${mount.type}${mount.readonly ? ' · ' + _('Read-only') : ''}` : dash,
					...(withSizes ? [mib(mount?.totalKiB), mib(mount?.usedKiB), mib(mount?.availableKiB)] : [])]);
				dom.content(output, [
					table([_('Storage'), _('Mount'), ...(withSizes ? [_('Total'), _('Used'), _('Available')] : [])], storage),
					table([_('Metric'), _('Value')], [
						[_('Available RAM'), mib(data.memoryAvailableKiB)],
						[_('Memory stall time (10-second average)'), percent(data.memoryPressure)],
						[_('I/O stall time (10-second average)'), percent(data.ioPressure)],
						[_('Writable device read since boot'), mib(data.io?.readKiB)],
						[_('Writable device written since boot'), mib(data.io?.writtenKiB)]
					])
				]);
			}
			catch {
				if (output.isConnected)
					dom.content(output, E('p', {}, _('Resource statistics could not be loaded.')));
			}
			finally {
				read.disabled = storageRead.disabled = false;
			}
		}
		return E('div', { id: 'dvram-resources' }, [E('h2', {}, _('Dvram Resources')),
			E('div', { style: 'display:flex;flex-wrap:wrap;gap:.5em' }, [read, storageRead]), output]);
	}
});
