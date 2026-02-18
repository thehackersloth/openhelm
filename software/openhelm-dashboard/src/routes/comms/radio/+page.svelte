<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface RadioState {
		connected: boolean;
		frequency: number;
		channel: number;
		channelName: string;
		mode: 'rx' | 'tx' | 'standby';
		squelch: number;
		power: 'high' | 'low';
		dscEnabled: boolean;
		mmsi: string;
	}

	interface DscMessage {
		id: string;
		timestamp: Date;
		type: 'distress' | 'urgency' | 'safety' | 'routine' | 'group';
		from: string;
		mmsi: string;
		position?: { lat: number; lon: number };
		message: string;
		acknowledged: boolean;
	}

	let radio: RadioState = {
		connected: true,
		frequency: 156.800,
		channel: 16,
		channelName: 'DISTRESS/SAFETY',
		mode: 'rx',
		squelch: 3,
		power: 'high',
		dscEnabled: true,
		mmsi: '123456789'
	};

	let dscMessages: DscMessage[] = [
		{
			id: '1',
			timestamp: new Date(Date.now() - 3600000),
			type: 'safety',
			from: 'Coast Guard',
			mmsi: '003669999',
			message: 'Weather warning: Gale force winds expected',
			acknowledged: true
		},
		{
			id: '2',
			timestamp: new Date(Date.now() - 7200000),
			type: 'routine',
			from: 'Marina Office',
			mmsi: '003660001',
			message: 'Slip assignment confirmation',
			acknowledged: true
		}
	];

	const channels = [
		{ num: '16', name: 'DISTRESS/SAFETY', freq: 156.800 },
		{ num: '9', name: 'CALLING', freq: 156.450 },
		{ num: '13', name: 'BRIDGE-TO-BRIDGE', freq: 156.650 },
		{ num: '68', name: 'MARINA', freq: 156.425 },
		{ num: '69', name: 'MARINA', freq: 156.475 },
		{ num: '71', name: 'MARINA', freq: 156.575 },
		{ num: '72', name: 'SHIP-TO-SHIP', freq: 156.625 },
		{ num: '6', name: 'INTERSHIP SAFETY', freq: 156.300 },
		{ num: '22A', name: 'COAST GUARD', freq: 157.100 }
	];

	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/radio`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.radio) radio = { ...radio, ...data.radio };
				if (data.dsc) dscMessages = [...data.dsc, ...dscMessages].slice(0, 50);
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function setChannel(channel: typeof channels[0]) {
		radio = { ...radio, channel: channel.num, channelName: channel.name, frequency: channel.freq };
		ws?.send(JSON.stringify({ action: 'setChannel', channel: channel.num }));
	}

	function setPower(power: 'high' | 'low') {
		radio = { ...radio, power };
		ws?.send(JSON.stringify({ action: 'setPower', power }));
	}

	function adjustSquelch(delta: number) {
		const newSquelch = Math.max(0, Math.min(9, radio.squelch + delta));
		radio = { ...radio, squelch: newSquelch };
		ws?.send(JSON.stringify({ action: 'setSquelch', squelch: newSquelch }));
	}

	function getDscTypeColor(type: string): string {
		switch (type) {
			case 'distress': return '#ff4444';
			case 'urgency': return '#ffaa00';
			case 'safety': return '#00aaff';
			default: return '#888888';
		}
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false });
	}
</script>

<svelte:head>
	<title>VHF Radio - OpenHelm</title>
</svelte:head>

<div class="radio-page">
	<header>
		<h1>VHF Radio</h1>
		<div class="connection-status" class:connected={radio.connected}>
			{radio.connected ? 'Connected' : 'Disconnected'}
		</div>
	</header>

	<div class="radio-grid">
		<!-- Main Radio Display -->
		<section class="card radio-display">
			<div class="frequency-display">
				<span class="channel">CH {radio.channel}</span>
				<span class="frequency">{radio.frequency.toFixed(3)} MHz</span>
				<span class="channel-name">{radio.channelName}</span>
			</div>

			<div class="mode-indicator" class:tx={radio.mode === 'tx'} class:rx={radio.mode === 'rx'}>
				{radio.mode.toUpperCase()}
			</div>

			<div class="radio-controls">
				<div class="control-group">
					<label>Power</label>
					<div class="button-group">
						<button class:active={radio.power === 'high'} on:click={() => setPower('high')}>HIGH (25W)</button>
						<button class:active={radio.power === 'low'} on:click={() => setPower('low')}>LOW (1W)</button>
					</div>
				</div>

				<div class="control-group">
					<label>Squelch: {radio.squelch}</label>
					<div class="button-group">
						<button on:click={() => adjustSquelch(-1)}>-</button>
						<div class="squelch-bar">
							<div class="squelch-level" style="width: {(radio.squelch / 9) * 100}%"></div>
						</div>
						<button on:click={() => adjustSquelch(1)}>+</button>
					</div>
				</div>
			</div>
		</section>

		<!-- Quick Channels -->
		<section class="card channels-card">
			<h2>Quick Channels</h2>
			<div class="channels-grid">
				{#each channels as channel}
					<button
						class="channel-button"
						class:active={radio.channel === channel.num}
						on:click={() => setChannel(channel)}
					>
						<span class="ch-num">{channel.num}</span>
						<span class="ch-name">{channel.name}</span>
					</button>
				{/each}
			</div>
		</section>

		<!-- DSC Status -->
		<section class="card dsc-card">
			<h2>DSC (Digital Selective Calling)</h2>
			<div class="dsc-status">
				<div class="dsc-info">
					<span class="label">MMSI:</span>
					<span class="value">{radio.mmsi}</span>
				</div>
				<div class="dsc-info">
					<span class="label">Status:</span>
					<span class="value" class:enabled={radio.dscEnabled}>{radio.dscEnabled ? 'Enabled' : 'Disabled'}</span>
				</div>
			</div>

			<div class="dsc-buttons">
				<button class="dsc-button distress">DISTRESS</button>
				<button class="dsc-button call">Individual Call</button>
				<button class="dsc-button call">All Ships</button>
			</div>
		</section>

		<!-- DSC Messages -->
		<section class="card messages-card">
			<h2>DSC Messages</h2>
			<div class="messages-list">
				{#each dscMessages as msg}
					<div class="message-row" class:unread={!msg.acknowledged}>
						<span class="msg-type" style="color: {getDscTypeColor(msg.type)}">{msg.type.toUpperCase()}</span>
						<span class="msg-from">{msg.from}</span>
						<span class="msg-text">{msg.message}</span>
						<span class="msg-time">{formatTime(msg.timestamp)}</span>
					</div>
				{/each}
				{#if dscMessages.length === 0}
					<div class="no-messages">No DSC messages</div>
				{/if}
			</div>
		</section>
	</div>
</div>

<style>
	.radio-page { padding: 1rem; max-width: 1200px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.connection-status { padding: 0.25rem 0.75rem; border-radius: 1rem; font-size: 0.875rem; background: var(--color-bg-secondary); }
	.connection-status.connected { color: var(--color-success); }

	.radio-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Radio Display */
	.radio-display { grid-column: span 2; }
	.frequency-display { text-align: center; padding: 1.5rem; background: #001122; border-radius: 0.5rem; margin-bottom: 1rem; }
	.channel { display: block; font-size: 1.5rem; color: #00ff00; font-family: monospace; }
	.frequency { display: block; font-size: 3rem; font-weight: bold; color: #00ff00; font-family: monospace; }
	.channel-name { display: block; font-size: 0.875rem; color: #00aa00; margin-top: 0.5rem; }

	.mode-indicator { text-align: center; padding: 0.5rem; font-size: 1.25rem; font-weight: bold; border-radius: 0.25rem; margin-bottom: 1rem; }
	.mode-indicator.rx { background: #004400; color: #00ff00; }
	.mode-indicator.tx { background: #440000; color: #ff0000; animation: pulse 0.5s infinite; }

	@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }

	.radio-controls { display: flex; gap: 2rem; }
	.control-group { flex: 1; }
	.control-group label { display: block; margin-bottom: 0.5rem; font-size: 0.875rem; color: var(--color-text-secondary); }
	.button-group { display: flex; gap: 0.5rem; align-items: center; }
	.button-group button { padding: 0.5rem 1rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }
	.button-group button.active { background: var(--color-accent); border-color: var(--color-accent); }
	.squelch-bar { flex: 1; height: 8px; background: var(--color-bg-tertiary); border-radius: 4px; overflow: hidden; }
	.squelch-level { height: 100%; background: var(--color-success); }

	/* Channels */
	.channels-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem; }
	.channel-button { padding: 0.75rem 0.5rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); border-radius: 0.25rem; cursor: pointer; text-align: center; }
	.channel-button.active { border-color: var(--color-accent); background: var(--color-accent); }
	.ch-num { display: block; font-size: 1.25rem; font-weight: bold; }
	.ch-name { display: block; font-size: 0.625rem; color: var(--color-text-secondary); text-transform: uppercase; }

	/* DSC */
	.dsc-status { display: flex; gap: 2rem; margin-bottom: 1rem; }
	.dsc-info .label { color: var(--color-text-secondary); margin-right: 0.5rem; }
	.dsc-info .value.enabled { color: var(--color-success); }
	.dsc-buttons { display: flex; gap: 0.5rem; }
	.dsc-button { flex: 1; padding: 0.75rem; border: none; border-radius: 0.25rem; font-weight: bold; cursor: pointer; }
	.dsc-button.distress { background: #ff0000; color: white; }
	.dsc-button.call { background: var(--color-bg-primary); color: var(--color-text-primary); border: 1px solid var(--color-border); }

	/* Messages */
	.messages-list { max-height: 300px; overflow-y: auto; }
	.message-row { display: grid; grid-template-columns: 80px 100px 1fr 60px; gap: 0.5rem; padding: 0.5rem; border-bottom: 1px solid var(--color-border); font-size: 0.875rem; }
	.message-row.unread { background: var(--color-bg-primary); }
	.msg-type { font-weight: bold; font-size: 0.75rem; }
	.msg-time { color: var(--color-text-secondary); }
	.no-messages { text-align: center; padding: 2rem; color: var(--color-text-secondary); }

	@media (max-width: 768px) {
		.radio-display { grid-column: span 1; }
		.radio-controls { flex-direction: column; gap: 1rem; }
	}
</style>
