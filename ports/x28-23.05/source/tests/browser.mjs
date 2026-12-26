/* SPDX-License-Identifier: GPL-2.0-only */
import { spawn } from 'node:child_process';
import { writeFile, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [browser, origin, screenshot] = process.argv.slice(2);
const route = process.env.DVRAM_TEST_ROUTE || 'dvram-cleaner';
const managed = process.env.DVRAM_TEST_MANAGED === '1';
const settingsMode = process.env.DVRAM_TEST_SETTINGS === '1';
const overview = route === 'dvram-cleaner' ? 'status_summary' : 'status';
if (!browser || !origin)
	throw new Error('Usage: node tests/browser.mjs <headless-chromium> <VM origin> [screenshot]');

const profile = await mkdtemp(join(tmpdir(), 'dvram-browser-'));
const chrome = spawn(browser, [
	'--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
	'--disable-background-networking', '--remote-debugging-address=127.0.0.1',
	'--remote-debugging-port=0', '--window-size=1280,920', '--user-data-dir=' + profile,
	'about:blank'
], { stdio: ['ignore', 'ignore', 'pipe'] });

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
let socket;
try {
	const port = await new Promise((resolve, reject) => {
		let log = '';
		const timer = setTimeout(() => reject(new Error(log || 'No DevTools endpoint')), 60000);
		chrome.stderr.on('data', chunk => {
			log += chunk;
			const m = /DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/.exec(log);
			if (m) {
				clearTimeout(timer);
				resolve(m[1]);
			}
		});
		chrome.on('error', err => { clearTimeout(timer); reject(err); });
		chrome.on('exit', () => { clearTimeout(timer); reject(new Error(log)); });
	});
	const targets = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
	const page = targets.find(target => target.type === 'page');
	if (!page)
		throw new Error('No browser page');
	socket = new WebSocket(page.webSocketDebuggerUrl);
	await new Promise((resolve, reject) => {
		socket.addEventListener('open', resolve, { once: true });
		socket.addEventListener('error', reject, { once: true });
	});

	let seq = 0;
	const pending = new Map();
	const exceptions = [];
	const requests = [];
	const lifecycle = {};
	let viewReady = false;
	socket.addEventListener('message', event => {
		const reply = JSON.parse(event.data);
		if (reply.method === 'Network.requestWillBeSent' && reply.params.request.postData) {
			try {
				const payload = JSON.parse(reply.params.request.postData);
				for (const rpc of [].concat(payload))
					if (rpc.method === 'call' && rpc.params?.[1] === route)
						requests.push(rpc.params[2]);
			}
			catch { /* Form posts and unrelated requests need no inspection. */ }
		}
		if (reply.method === 'Runtime.exceptionThrown') {
			const details = reply.params.exceptionDetails;
			exceptions.push({ viewReady, text: details.text, reason: details.exception?.description ?? details.exception?.value,
				url: details.url, line: details.lineNumber, stack: details.stackTrace?.callFrames });
		}
		const callback = pending.get(reply.id);
		if (callback) {
			pending.delete(reply.id);
			clearTimeout(callback.timer);
			if (reply.error) callback.reject(new Error(JSON.stringify(reply.error)));
			else callback.resolve(reply.result);
		}
	});

	function call(method, params = {}) {
		const id = ++seq;
		return new Promise((resolve, reject) => {
			const timer = setTimeout(() => {
				pending.delete(id);
				reject(new Error('Browser command timed out: ' + method));
			}, method === 'Page.navigate' ? 30000 : 6000);
			pending.set(id, { resolve, reject, timer });
			socket.send(JSON.stringify({ id, method, params }));
		});
	}

	async function evaluate(expression) {
		const r = await call('Runtime.evaluate', { expression, returnByValue: true });
		return r.result?.value;
	}

	async function waitFor(expression, diagnostic) {
		for (let tries = 0; tries < 75; tries++) {
			try {
				const result = await evaluate(expression);
				if (result) return result;
			}
			catch (error) {
				if (tries === 74) throw error;
			}
			await delay(200);
		}
		throw new Error(diagnostic + '\n' + await evaluate('document.body?.innerText.slice(0,2000)'));
	}

	await call('Runtime.enable');
	await call('Page.enable');
	if (managed)
		await call('Network.enable', { maxPostDataSize: 16384 });
	const canonicalPath = '/cgi-bin/luci/admin/services/' + route;
	const legacyPath = '/cgi-bin/luci/admin/status/' + route;
	const url = origin + canonicalPath;
	await call('Page.navigate', { url });
	const resources = route === 'dvram-resources';
	const app = resources ? "document.querySelector('#dvram-resources')" : "document.querySelector('#dvram-cleaner')";
	const landing = await waitFor(
		app + " ? 'app' : document.querySelector('[name=luci_password]') ? 'login' : ''",
		'LuCI app or VM login did not render'
	);
	if (landing === 'login') {
		const password = JSON.stringify(process.env.DVRAM_TEST_PASSWORD || '');
		await evaluate("(function(){const p=document.querySelector('[name=luci_password]');p.value=" +
			password + ";p.form.requestSubmit()})()");
	}
	let outcome;
	if (resources) {
		await waitFor(app + "?.innerText.includes('Read resources')", 'Resource view did not render');
		viewReady = true;
		await delay(3500);
		if (requests.length)
			throw new Error('Resource view issued a request on open or while idle');
		const read = app + '.querySelector("button")';
		const storage = app + '.querySelectorAll("button")[1]';
		const splitRead = await evaluate(`!!${storage}`);
		await evaluate('Object.defineProperty(document, "hidden", { configurable: true, value: true }); ' + read + '.click()');
		await delay(350);
		if (requests.length)
			throw new Error('The hidden resource view issued a request');
		await evaluate('delete document.hidden; ' + read + '.click(); ' + read + '.click()');
		await waitFor(app + "?.innerText.includes('/overlay') && " + app + "?.innerText.includes('Available RAM')",
			'Resource table did not update');
		await delay(350);
		if (String(requests) !== (splitRead ? 'status_quick' : 'status'))
			throw new Error('Resource view performed unexpected RPC: ' + JSON.stringify(requests));
		const lifecycle = { open: [], idle: [], hidden: [], duplicate_click: requests.slice() };
		if (splitRead) {
			requests.length = 0;
			await evaluate(storage + '.click()');
			await waitFor(`Array.from(${app}.querySelectorAll('dt')).some(label =>
				label.textContent === 'Available' && /[0-9.]+ MiB/.test(label.nextElementSibling?.textContent)) ||
				${app}.querySelector('th:nth-child(5)')?.textContent === 'Available'`, 'Storage sizes did not render');
			if (String(requests) !== 'status')
				throw new Error('Storage size read performed unexpected RPC: ' + JSON.stringify(requests));
			lifecycle.storage_read = requests.slice();
		}
		outcome = { lifecycle, read_table: true };
	}
	else {
		await waitFor(app + "?.innerText.includes('Available RAM')", 'Memory status did not render');
		viewReady = true;
		const click = "(label, scope = document) => Array.from(scope.querySelectorAll('button')).find(b => b.textContent.trim() === label)?.click()";
		const hasTabs = await evaluate(`!!${app}.querySelector('[role=tablist]')`);
		const visible = hasTabs ? app + ".querySelector('[role=tabpanel]:not([hidden])')"
			: app + "?.innerText.includes('Available RAM')";
		const ready = visible + " && !Array.from(" + app + ".querySelectorAll('button')).find(b => b.textContent.trim() === 'Refresh')?.disabled";
		const selectTab = key => evaluate(`document.getElementById('dvram-tab-${key}').click()`);
		const clickApp = label => evaluate(`(${click})(${JSON.stringify(label)}, ${app})`);
		const hide = 'Object.defineProperty(document, "hidden", { configurable: true, value: true })';
		const show = 'delete document.hidden';
		const advanced = app + '.querySelector(":scope > details")';
		const hasAdvanced = await evaluate(`!!${advanced}`);
		const toggleAdvanced = () => evaluate(advanced + '.querySelector("summary").click()');
		const cacheButton = `Array.from(${app}.querySelectorAll('button')).some(b => b.textContent.trim() === 'Reclaim cache')`;
		let settingsPanelLoaded = false;
		if (settingsMode && hasTabs && route === 'dvram-cleaner') {
			await selectTab('zram');
			await clickApp('Load zram details');
			await waitFor(app + "?.innerText.includes('Settings for next start')", 'zram details did not render');
			await evaluate("Array.from(document.querySelectorAll('#dvram-panel-zram summary')).find(e => e.textContent.trim() === 'Settings for next start')?.click()");
			await waitFor(app + "?.querySelector('input[aria-label=\"Capacity (MiB)\"]') && " +
				app + "?.innerText.includes('Save zram settings')", 'On-demand zram settings did not load');
			settingsPanelLoaded = true;
			await selectTab('cache');
		}

		function assertRequests(phase, ...expected) {
			const actual = requests.splice(0);
			if (String(actual) !== String(expected))
				throw new Error(`${phase}: expected RPC ${JSON.stringify(expected)}, received ${JSON.stringify(actual)}`);
			lifecycle[phase] = actual;
		}

		if (managed) {
			assertRequests('visible_open', overview);
			await delay(3500);
			assertRequests('foreground_idle');
			await evaluate(hide);
			await clickApp('Refresh');
			await delay(350);
			assertRequests('hidden_refresh');
			await evaluate(show);
			await delay(350);
			assertRequests('visibility_return');

			if (route === 'dvram-cleaner') {
				if (hasTabs) {
					if (await evaluate(cacheButton))
						throw new Error('Cache actions appeared on the overview tab');
					await evaluate(`(() => {
						const tab = document.getElementById('dvram-tab-overview');
						tab.focus();
						tab.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
					})()`);
					await waitFor("document.activeElement?.id === 'dvram-tab-memory' && " +
						"document.getElementById('dvram-tab-memory').getAttribute('aria-selected') === 'true'", 'Tab keyboard selection failed');
					await selectTab('zram');
					await waitFor(app + "?.innerText.includes('Load zram details')", 'zram pane did not render');
					assertRequests('local_tab_navigation');
				}
				if (hasAdvanced) {
					if (await evaluate(advanced + '.open || ' + cacheButton))
						throw new Error('Advanced controls appeared on the default view');
					await toggleAdvanced();
					await waitFor(cacheButton, 'Advanced cache controls did not appear');
					assertRequests('advanced_open');
				}
				await clickApp('Load zram details');
				await waitFor(app + "?.innerText.includes('Install the official zram-swap package')", 'zram details did not load');
				assertRequests('open_zram_details', 'status_devices');
				if (hasTabs) {
					await selectTab('overview');
					await selectTab('zram');
					await waitFor(app + "?.innerText.includes('Load zram details')", 'Returning to zram should require a new explicit detail read');
					assertRequests('return_to_zram_tab');
					await selectTab('cache');
					await waitFor(cacheButton, 'Cache tab did not render its actions');
				}
				else if (hasAdvanced) {
					await toggleAdvanced();
					await waitFor('!(' + cacheButton + ')', 'Closing Advanced did not dismiss the controls');
					assertRequests('advanced_close');
					await toggleAdvanced();
					await waitFor(cacheButton, 'Advanced controls did not reopen');
				}
				else {
					await clickApp('Hide zram details');
				}
				if (!hasTabs)
					await waitFor(app + "?.innerText.includes('Load zram details')", 'zram details did not close');
				assertRequests('close_zram_details');
			}
		}
		else if (hasTabs) {
			await selectTab('cache');
			await waitFor(cacheButton, 'Cache tab did not render its actions');
		}
		else if (hasAdvanced) {
			await toggleAdvanced();
			await waitFor(cacheButton, 'Advanced cache controls did not appear');
		}
		await evaluate('(' + click + ")('Reclaim cache', " + app + ')');
		await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Confirmation did not render');
		await evaluate('(' + click + ")('Cancel', document.querySelector('.modal'))");
		await waitFor("!document.body.innerText.includes('Run a one-time cache reclaim?')", 'Confirmation did not close');
		if (managed)
			assertRequests('cancel_reclaim');
		await evaluate(`(() => { (${click})('Refresh', ${app}); (${click})('Refresh', ${app}); })()`);
		await waitFor(ready, 'Refresh did not complete');
		if (managed)
			assertRequests('duplicate_refresh', route === 'dvram-cleaner' ? 'check' : overview);
		await evaluate('(' + click + ")('Reclaim cache', " + app + ')');
		await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Second confirmation did not render');
		await evaluate('(' + click + ")('Reclaim cache', document.querySelector('.modal'))");
		const reclaimResult = await waitFor(app + "?.innerText.includes('Cache request accepted.') ? 'reclaimed' : " +
			app + "?.innerText.includes('No action ran.') || " + app + "?.innerText.includes('No cleanup ran.') ? 'traffic_busy' : ''",
			'Confirmed reclaim returned no result');
		if (managed)
			assertRequests('visible_reclaim', 'reclaim');
		if (reclaimResult === 'reclaimed')
			await waitFor(app + "?.innerText.includes('RAM: ')", 'Missing before and after RAM');

		if (managed) {
			if (reclaimResult === 'reclaimed') {
				await clickApp('Reclaim cache');
				await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Cooldown confirmation did not render');
				await evaluate('(' + click + ")('Reclaim cache', document.querySelector('.modal'))");
				await waitFor(app + "?.innerText.includes('Retry in ')", 'Cooldown was not shown');
				assertRequests('cooldown_without_refresh', 'reclaim');
			}
			await clickApp('Reclaim cache');
			await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Hidden case confirmation did not render');
			await evaluate(`(() => { (${click})('Reclaim cache', document.querySelector('.modal')); ${hide}; })()`);
			await waitFor(app + "?.innerText.includes('Refresh to read memory statistics.')", 'Hidden action did not finish');
			assertRequests('hide_during_reclaim', 'reclaim');

			const { identifier } = await call('Page.addScriptToEvaluateOnNewDocument', { source: hide });
			await call('Page.navigate', { url: url + '?dvram-test-hidden=1' });
			await waitFor("location.search === '?dvram-test-hidden=1' && " + app + "?.innerText.includes('Refresh to read memory statistics.')", 'Hidden initial view did not render');
			await delay(500);
			assertRequests('hidden_open');
			await call('Page.removeScriptToEvaluateOnNewDocument', { identifier });
			await evaluate(show);
			await clickApp('Refresh');
			await waitFor(ready, 'Foreground resume refresh did not complete');
			assertRequests('explicit_resume', overview);
		}
		outcome = { luCI_view_rendered: true, refresh: true, confirmation_cancel: true, confirmation_reclaim: reclaimResult,
			settings_panel_loaded: settingsPanelLoaded,
			...(managed ? { lifecycle } : {}) };
	}
	const menuPaths = await waitFor(`(() => {
		const paths = [...document.querySelectorAll('a[href]')].map(a => a.pathname);
		return paths.includes(${JSON.stringify(canonicalPath)}) && paths;
	})()`, 'Installed module was missing from Services');
	if (menuPaths.includes(legacyPath))
		throw new Error('Legacy URL was also shown in the navigation');
	if (screenshot) {
		const image = await call('Page.captureScreenshot', { format: 'png' });
		await writeFile(screenshot, Buffer.from(image.data, 'base64'));
	}
	await call('Page.navigate', { url: origin + legacyPath });
	await waitFor(`location.pathname === ${JSON.stringify(legacyPath)} && ${app}`, 'Old bookmark did not resolve');
	outcome.menu = { canonical: canonicalPath, legacy_hidden: true, legacy_bookmark_works: true };
	// Stock LuCI may request uci/get before the isolated guest's login completes.
	const errors = exceptions.filter(e => e.viewReady || !e.url?.includes('/luci.js') ||
		!e.reason?.includes('RPC call to uci/get failed with error -32002: Access denied'));
	if (errors.length)
		throw new Error('Browser exceptions: ' + JSON.stringify(errors));
	console.log(JSON.stringify({ browser: 'Chromium', unauthenticated_luci_uci_warnings: exceptions.length, ...outcome }));
}
finally {
	socket?.close();
	chrome.kill();
	await new Promise(resolve => {
		if (chrome.exitCode !== null || chrome.signalCode !== null) resolve();
		else chrome.once('exit', resolve);
	});
	await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
