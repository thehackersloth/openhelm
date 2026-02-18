<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface WinlinkState {
		connected: boolean;
		callsign: string;
		grid: string;
		lastCheck: Date | null;
		pendingOutbound: number;
		gateway: string | null;
		frequency: number | null;
		mode: 'idle' | 'connecting' | 'sending' | 'receiving';
	}

	interface Email {
		id: string;
		type: 'inbound' | 'outbound';
		from: string;
		to: string;
		subject: string;
		body: string;
		timestamp: Date;
		status: 'sent' | 'delivered' | 'pending' | 'draft' | 'failed';
		attachments: string[];
	}

	interface Gateway {
		callsign: string;
		frequency: number;
		mode: string;
		distance: number;
		lastHeard: Date;
	}

	let winlink: WinlinkState = {
		connected: false,
		callsign: 'WA1ABC',
		grid: 'FN42',
		lastCheck: new Date(Date.now() - 7200000),
		pendingOutbound: 2,
		gateway: null,
		frequency: null,
		mode: 'idle'
	};

	let emails: Email[] = [
		{
			id: '1',
			type: 'inbound',
			from: 'weather@noaa.gov',
			to: 'WA1ABC@winlink.org',
			subject: 'Offshore Forecast - Western Atlantic',
			body: 'OFFSHORE WATERS FORECAST...',
			timestamp: new Date(Date.now() - 3600000),
			status: 'delivered',
			attachments: []
		},
		{
			id: '2',
			type: 'outbound',
			from: 'WA1ABC@winlink.org',
			to: 'home@email.com',
			subject: 'Position Report - Day 5',
			body: 'All well aboard. Position 42°15N 065°30W...',
			timestamp: new Date(Date.now() - 1800000),
			status: 'pending',
			attachments: []
		},
		{
			id: '3',
			type: 'outbound',
			from: 'WA1ABC@winlink.org',
			to: 'query@saildocs.com',
			subject: 'send GFS:42N,65W|5,5|0,6..72|WIND,WAVES',
			body: '',
			timestamp: new Date(Date.now() - 600000),
			status: 'pending',
			attachments: []
		}
	];

	let gateways: Gateway[] = [
		{ callsign: 'WL2K-1', frequency: 14.105, mode: 'VARA', distance: 245, lastHeard: new Date(Date.now() - 300000) },
		{ callsign: 'WL2K-2', frequency: 7.102, mode: 'VARA', distance: 380, lastHeard: new Date(Date.now() - 600000) },
		{ callsign: 'WL2K-3', frequency: 3.596, mode: 'ARDOP', distance: 520, lastHeard: new Date(Date.now() - 1200000) }
	];

	let newEmail = { to: '', subject: '', body: '' };
	let selectedEmail: Email | null = null;
	let showCompose = false;
	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/winlink`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.winlink) winlink = { ...winlink, ...data.winlink };
				if (data.emails) emails = data.emails;
				if (data.gateways) gateways = data.gateways;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function checkMail() {
		winlink = { ...winlink, mode: 'connecting' };
		ws?.send(JSON.stringify({ action: 'checkMail' }));
	}

	function sendPending() {
		winlink = { ...winlink, mode: 'sending' };
		ws?.send(JSON.stringify({ action: 'sendPending' }));
	}

	function sendEmail() {
		if (!newEmail.to.trim() || !newEmail.subject.trim()) return;

		const email: Email = {
			id: Date.now().toString(),
			type: 'outbound',
			from: `${winlink.callsign}@winlink.org`,
			to: newEmail.to,
			subject: newEmail.subject,
			body: newEmail.body,
			timestamp: new Date(),
			status: 'pending',
			attachments: []
		};

		emails = [email, ...emails];
		winlink = { ...winlink, pendingOutbound: winlink.pendingOutbound + 1 };
		ws?.send(JSON.stringify({ action: 'queueEmail', email }));
		newEmail = { to: '', subject: '', body: '' };
		showCompose = false;
	}

	function requestWeather(type: string) {
		let subject = '';
		switch (type) {
			case 'gfs':
				subject = 'send GFS:42N,65W|5,5|0,6..72|WIND,WAVES';
				break;
			case 'offshore':
				subject = 'send Offshore';
				break;
			case 'high_seas':
				subject = 'send High Seas';
				break;
		}
		newEmail = { to: 'query@saildocs.com', subject, body: '' };
		showCompose = true;
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false });
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
	}

	function getModeColor(mode: string): string {
		switch (mode) {
			case 'connecting': return 'var(--color-warning)';
			case 'sending': return 'var(--color-accent)';
			case 'receiving': return 'var(--color-success)';
			default: return 'var(--color-text-secondary)';
		}
	}

	function getStatusIcon(status: string): string {
		switch (status) {
			case 'delivered': return '✓✓';
			case 'sent': return '✓';
			case 'pending': return '⏳';
			case 'failed': return '✗';
			default: return '';
		}
	}

	$: inboundCount = emails.filter(e => e.type === 'inbound').length;
	$: outboundCount = emails.filter(e => e.type === 'outbound').length;
</script>

<svelte:head>
	<title>Winlink Email - OpenHelm</title>
</svelte:head>

<div class="winlink-page">
	<header>
		<h1>Winlink Email</h1>
		<div class="connection-status" class:active={winlink.mode !== 'idle'}>
			{winlink.mode === 'idle' ? 'Ready' : winlink.mode}
		</div>
	</header>

	<div class="winlink-grid">
		<!-- Station Info -->
		<section class="card station-card">
			<h2>Station</h2>
			<div class="station-info">
				<div class="info-row">
					<span class="label">Callsign</span>
					<span class="value callsign">{winlink.callsign}</span>
				</div>
				<div class="info-row">
					<span class="label">Grid</span>
					<span class="value">{winlink.grid}</span>
				</div>
				<div class="info-row">
					<span class="label">Last Check</span>
					<span class="value">{winlink.lastCheck ? formatTime(winlink.lastCheck) : 'Never'}</span>
				</div>
				<div class="info-row">
					<span class="label">Pending</span>
					<span class="value pending">{winlink.pendingOutbound} outbound</span>
				</div>
			</div>
			<div class="station-actions">
				<button class="action-btn primary" on:click={checkMail} disabled={winlink.mode !== 'idle'}>
					Check Mail
				</button>
				<button class="action-btn" on:click={sendPending} disabled={winlink.mode !== 'idle' || winlink.pendingOutbound === 0}>
					Send ({winlink.pendingOutbound})
				</button>
			</div>
		</section>

		<!-- Quick Weather Requests -->
		<section class="card weather-card">
			<h2>SailDocs Requests</h2>
			<div class="weather-buttons">
				<button class="weather-btn" on:click={() => requestWeather('gfs')}>
					<span class="icon">🌊</span>
					<span class="name">GFS GRIB</span>
					<span class="desc">Wind & Waves forecast</span>
				</button>
				<button class="weather-btn" on:click={() => requestWeather('offshore')}>
					<span class="icon">⚓</span>
					<span class="name">Offshore</span>
					<span class="desc">NOAA text forecast</span>
				</button>
				<button class="weather-btn" on:click={() => requestWeather('high_seas')}>
					<span class="icon">🌍</span>
					<span class="name">High Seas</span>
					<span class="desc">Atlantic/Pacific</span>
				</button>
			</div>
		</section>

		<!-- Available Gateways -->
		<section class="card gateways-card">
			<h2>Available Gateways</h2>
			<div class="gateways-list">
				{#each gateways as gw}
					<div class="gateway-row">
						<span class="gw-callsign">{gw.callsign}</span>
						<span class="gw-freq">{gw.frequency.toFixed(3)} MHz</span>
						<span class="gw-mode">{gw.mode}</span>
						<span class="gw-distance">{gw.distance} nm</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Compose / Email View -->
		{#if showCompose}
			<section class="card compose-card">
				<div class="compose-header">
					<h2>Compose</h2>
					<button class="close-btn" on:click={() => showCompose = false}>×</button>
				</div>
				<div class="compose-form">
					<input type="text" bind:value={newEmail.to} placeholder="To (email or callsign@winlink.org)" />
					<input type="text" bind:value={newEmail.subject} placeholder="Subject" />
					<textarea bind:value={newEmail.body} placeholder="Message (keep brief - HF bandwidth is limited)"></textarea>
					<div class="compose-footer">
						<span class="size-info">{newEmail.body.length} chars</span>
						<div class="compose-actions">
							<button class="cancel-btn" on:click={() => showCompose = false}>Cancel</button>
							<button class="send-btn" on:click={sendEmail} disabled={!newEmail.to.trim()}>Queue</button>
						</div>
					</div>
				</div>
			</section>
		{:else if selectedEmail}
			<section class="card email-view-card">
				<div class="email-view-header">
					<button class="back-btn" on:click={() => selectedEmail = null}>← Back</button>
				</div>
				<div class="email-content">
					<div class="email-meta">
						<div class="meta-row">
							<span class="label">From:</span>
							<span class="value">{selectedEmail.from}</span>
						</div>
						<div class="meta-row">
							<span class="label">To:</span>
							<span class="value">{selectedEmail.to}</span>
						</div>
						<div class="meta-row">
							<span class="label">Date:</span>
							<span class="value">{formatDate(selectedEmail.timestamp)} {formatTime(selectedEmail.timestamp)}</span>
						</div>
					</div>
					<h3 class="email-subject">{selectedEmail.subject}</h3>
					<div class="email-body">{selectedEmail.body}</div>
				</div>
			</section>
		{:else}
			<section class="card emails-card">
				<div class="emails-header">
					<h2>Messages ({emails.length})</h2>
					<button class="compose-btn" on:click={() => showCompose = true}>+ Compose</button>
				</div>
				<div class="emails-list">
					{#each emails as email}
						<button class="email-row" class:outbound={email.type === 'outbound'} on:click={() => selectedEmail = email}>
							<span class="email-direction">{email.type === 'outbound' ? '→' : '←'}</span>
							<div class="email-info">
								<span class="email-contact">{email.type === 'outbound' ? email.to : email.from}</span>
								<span class="email-subject">{email.subject}</span>
							</div>
							<div class="email-meta">
								<span class="email-time">{formatTime(email.timestamp)}</span>
								{#if email.type === 'outbound'}
									<span class="email-status">{getStatusIcon(email.status)}</span>
								{/if}
							</div>
						</button>
					{/each}
					{#if emails.length === 0}
						<div class="no-emails">No messages</div>
					{/if}
				</div>
			</section>
		{/if}
	</div>
</div>

<style>
	.winlink-page { padding: 1rem; max-width: 1200px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.connection-status { padding: 0.25rem 0.75rem; border-radius: 1rem; font-size: 0.875rem; background: var(--color-bg-secondary); text-transform: capitalize; }
	.connection-status.active { color: var(--color-warning); }

	.winlink-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Station */
	.station-info { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.info-row { display: flex; justify-content: space-between; }
	.info-row .label { color: var(--color-text-secondary); }
	.callsign { font-family: monospace; font-weight: bold; font-size: 1.25rem; }
	.pending { color: var(--color-warning); }
	.station-actions { display: flex; gap: 0.5rem; }
	.action-btn { flex: 1; padding: 0.75rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }
	.action-btn.primary { background: var(--color-accent); border-color: var(--color-accent); color: white; }
	.action-btn:disabled { opacity: 0.5; cursor: not-allowed; }

	/* Weather */
	.weather-buttons { display: flex; flex-direction: column; gap: 0.5rem; }
	.weather-btn { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); border-radius: 0.25rem; cursor: pointer; text-align: left; }
	.weather-btn .icon { font-size: 1.5rem; }
	.weather-btn .name { font-weight: 500; color: var(--color-text-primary); }
	.weather-btn .desc { font-size: 0.75rem; color: var(--color-text-secondary); margin-left: auto; }

	/* Gateways */
	.gateways-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.gateway-row { display: grid; grid-template-columns: 80px 100px 60px 70px; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; font-size: 0.875rem; }
	.gw-callsign { font-family: monospace; font-weight: 500; }
	.gw-freq { font-family: monospace; }
	.gw-mode { color: var(--color-accent); }
	.gw-distance { color: var(--color-text-secondary); text-align: right; }

	/* Emails */
	.emails-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.emails-header h2 { margin: 0; }
	.compose-btn { padding: 0.5rem 1rem; background: var(--color-accent); color: white; border: none; border-radius: 0.25rem; cursor: pointer; }
	.emails-list { display: flex; flex-direction: column; gap: 0.25rem; max-height: 400px; overflow-y: auto; }
	.email-row { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); border-radius: 0.25rem; cursor: pointer; text-align: left; width: 100%; }
	.email-row:hover { border-color: var(--color-accent); }
	.email-direction { font-size: 1.25rem; color: var(--color-text-secondary); width: 24px; }
	.email-row.outbound .email-direction { color: var(--color-accent); }
	.email-info { flex: 1; min-width: 0; }
	.email-contact { display: block; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.email-row .email-subject { display: block; font-size: 0.75rem; color: var(--color-text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.email-meta { display: flex; flex-direction: column; align-items: flex-end; gap: 0.25rem; }
	.email-time { font-size: 0.75rem; color: var(--color-text-secondary); }
	.email-status { font-size: 0.75rem; }
	.no-emails { text-align: center; padding: 2rem; color: var(--color-text-secondary); }

	/* Compose */
	.compose-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.compose-header h2 { margin: 0; }
	.close-btn { background: none; border: none; font-size: 1.5rem; color: var(--color-text-secondary); cursor: pointer; }
	.compose-form { display: flex; flex-direction: column; gap: 0.5rem; }
	.compose-form input, .compose-form textarea { padding: 0.5rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); color: var(--color-text-primary); border-radius: 0.25rem; }
	.compose-form textarea { min-height: 150px; resize: vertical; }
	.compose-footer { display: flex; justify-content: space-between; align-items: center; }
	.size-info { font-size: 0.75rem; color: var(--color-text-secondary); }
	.compose-actions { display: flex; gap: 0.5rem; }
	.cancel-btn { padding: 0.5rem 1rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }
	.send-btn { padding: 0.5rem 1rem; background: var(--color-accent); color: white; border: none; border-radius: 0.25rem; cursor: pointer; }
	.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }

	/* Email View */
	.email-view-header { margin-bottom: 1rem; }
	.back-btn { background: none; border: none; color: var(--color-accent); cursor: pointer; font-size: 0.875rem; }
	.email-content .email-meta { margin-bottom: 1rem; padding-bottom: 1rem; border-bottom: 1px solid var(--color-border); }
	.meta-row { display: flex; gap: 0.5rem; font-size: 0.875rem; }
	.meta-row .label { color: var(--color-text-secondary); width: 50px; }
	.email-content .email-subject { margin: 0 0 1rem 0; font-size: 1.125rem; }
	.email-body { font-size: 0.875rem; white-space: pre-wrap; line-height: 1.5; }

	.emails-card { grid-column: span 2; }

	@media (max-width: 768px) {
		.emails-card { grid-column: span 1; }
	}
</style>
