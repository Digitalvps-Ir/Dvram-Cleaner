/* SPDX-License-Identifier: GPL-2.0-only */
import { spawn } from 'node:child_process';
import { writeFile, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [browser, origin, screenshot] = process.argv.slice(2);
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
		const timer = setTimeout(() => reject(new Error(log || 'No DevTools endpoint')), 12000);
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
	let viewReady = false;
	socket.addEventListener('message', event => {
		const reply = JSON.parse(event.data);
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
			}, 6000);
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
	await call('Page.navigate', { url: origin + '/cgi-bin/luci/admin/status/' + (process.env.DVRAM_TEST_ROUTE || 'dvram-cleaner') });
	const landing = await waitFor(
		"document.querySelector('#dvram-cleaner') ? 'app' : document.querySelector('[name=luci_password]') ? 'login' : ''",
		'LuCI app or VM login did not render'
	);
	if (landing === 'login') {
		const password = JSON.stringify(process.env.DVRAM_TEST_PASSWORD || '');
		await evaluate("(function(){const p=document.querySelector('[name=luci_password]');p.value=" +
			password + ";p.form.requestSubmit()})()");
	}
	const app = "document.querySelector('#dvram-cleaner')";
	await waitFor(app + "?.innerText.includes('Available RAM')", 'Memory status did not render');
	viewReady = true;
	const click = "(label, scope = document) => Array.from(scope.querySelectorAll('button')).find(b => b.textContent.trim() === label)?.click()";
	await evaluate('(' + click + ")('Reclaim cache', " + app + ')');
	await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Confirmation did not render');
	await evaluate('(' + click + ")('Cancel', document.querySelector('.modal'))");
	await waitFor("!document.body.innerText.includes('Run a one-time cache reclaim?')", 'Confirmation did not close');
	await evaluate('(' + click + ")('Refresh', " + app + ')');
	await waitFor(app + "?.innerText.includes('Available RAM') && !Array.from(" + app + ".querySelectorAll('button')).find(b => b.textContent.trim() === 'Refresh')?.disabled", 'Refresh did not complete');
	await evaluate('(' + click + ")('Reclaim cache', " + app + ')');
	await waitFor("document.querySelector('.modal')?.innerText.includes('Run a one-time cache reclaim?')", 'Second confirmation did not render');
	await evaluate('(' + click + ")('Reclaim cache', document.querySelector('.modal'))");
	await waitFor(app + "?.innerText.includes('The kernel accepted the cache reclaim request.')", 'Confirmed reclaim did not succeed');

	if (screenshot) {
		const image = await call('Page.captureScreenshot', { format: 'png' });
		await writeFile(screenshot, Buffer.from(image.data, 'base64'));
	}
	// Stock LuCI may request uci/get before the isolated guest's login completes.
	const errors = exceptions.filter(e => e.viewReady || !e.url?.includes('/luci.js') ||
		!e.reason?.includes('RPC call to uci/get failed with error -32002: Access denied'));
	if (errors.length)
		throw new Error('Browser exceptions: ' + JSON.stringify(errors));
	console.log(JSON.stringify({ browser: 'Chromium', luCI_view_rendered: true, refresh: true,
		confirmation_cancel: true, confirmation_reclaim: true, unauthenticated_luci_uci_warnings: exceptions.length }));
}
finally {
	socket?.close();
	chrome.kill();
	await new Promise(resolve => {
		if (chrome.exitCode !== null || chrome.signalCode !== null) resolve();
		else chrome.once('exit', resolve);
	});
	await rm(profile, { recursive: true, force: true });
}
