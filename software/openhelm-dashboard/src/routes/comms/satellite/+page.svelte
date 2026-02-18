<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface SatcomState {
		provider: 'iridium' | 'inreach' | 'isatphone';
		deviceName: string;
		connected: boolean;
		signalStrength: number;
		batteryLevel: number;
		lastSync: Date | null;
		credits: number;
		position?: { lat: number; lon: number };
	}

	interface Message {
		id: string;
		type: 'inbound' | 'outbound';
		from: string;
		to: string;
		text: string;
		timestamp: Date;
		status: 'sent' | 'delivered' | 'pending' | 'failed';
	}

	interface Contact {
		id: string;
		name: string;
		address: string;
		type: 'email' | 'sms' | 'inreach';
	}

	let satcom: SatcomState = {
		provider: 'iridium',
		deviceName: 'Iridium GO!',
		connected: true,
		signalStrength: 4,
		batteryLevel: 78,
		lastSync: new Date(Date.now() - 300000),
		credits: 156,
		position: { lat: 48.8566, lon: -2.3522 }
	};

	let messages: Message[] = [
		{ id: '1', type: 'outbound', from: 'You', to: 'Home', text: 'All well. Position 48°51N 002°21W. ETA Brest 1800 local.', timestamp: new Date(Date.now() - 3600000), status: 'delivered' },
		{ id: '2', type: 'inbound', from: 'Home', to: 'You', text: 'Received. Weather looks good. Have a safe trip!', timestamp: new Date(Date.now() - 1800000), status: 'delivered' },
		{ id: '3', type: 'outbound', from: 'You', to: 'Marina Brest', text: 'Request berth reservation for 45ft sailboat, arriving tonight.', timestamp: new Date(Date.now() - 600000), status: 'pending' }
	];

	let contacts: Contact[] = [
		{ id: '1', name: 'Home', address: 'home@email.com', type: 'email' },
		{ id: '2', name: 'Emergency Contact', address: '+1234567890', type: 'sms' },
		{ id: '3', name: 'Marina Brest', address: 'port@brest.fr', type: 'email' },
		{ id: '4', name: 'Sailing Buddy', address: 'INREACH123456', type: 'inreach' }
	];

	let newMessage = '';
	let selectedContact = '';
	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/satcom`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.satcom) satcom = { ...satcom, ...data.satcom };
				if (data.messages) messages = data.messages;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function sendMessage() {
		if (!newMessage.trim() || !selectedContact) return;

		const msg: Message = {
			id: Date.now().toString(),
			type: 'outbound',
			from: 'You',
			to: contacts.find(c => c.id === selectedContact)?.name || 'Unknown',
			text: newMessage,
			timestamp: new Date(),
			status: 'pending'
		};

		messages = [msg, ...messages];
		ws?.send(JSON.stringify({ action: 'sendMessage', contactId: selectedContact, text: newMessage }));
		newMessage = '';
	}

	function sendPositionReport() {
		ws?.send(JSON.stringify({ action: 'sendPosition' }));
	}

	function sendCheckIn() {
		ws?.send(JSON.stringify({ action: 'checkIn' }));
	}

	function getSignalBars(strength: number): string {
		return '█'.repeat(strength) + '░'.repeat(5 - strength);
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false });
	}

	function getStatusColor(status: string): string {
		switch (status) {
			case 'delivered': return 'var(--color-success)';
			case 'sent': return 'var(--color-accent)';
			case 'pending': return 'var(--color-warning)';
			case 'failed': return 'var(--color-danger)';
			default: return 'var(--color-text-secondary)';
		}
	}
</script>

<svelte:head>
	<title>Satellite Communications - OpenHelm</title>
</svelte:head>

<div class="satcom-page">
	<header>
		<h1>Satellite Communications</h1>
		<div class="connection-status" class:connected={satcom.connected}>
			{satcom.connected ? 'Online' : 'Offline'}
		</div>
	</header>

	<div class="satcom-grid">
		<!-- Device Status -->
		<section class="card device-card">
			<h2>{satcom.deviceName}</h2>
			<div class="device-status">
				<div class="status-row">
					<span class="label">Signal</span>
					<span class="value signal">{getSignalBars(satcom.signalStrength)}</span>
				</div>
				<div class="status-row">
					<span class="label">Battery</span>
					<div class="battery-indicator">
						<div class="battery-fill" style="width: {satcom.batteryLevel}%"></div>
					</div>
					<span class="value">{satcom.batteryLevel}%</span>
				</div>
				<div class="status-row">
					<span class="label">Credits</span>
					<span class="value">{satcom.credits}</span>
				</div>
				<div class="status-row">
					<span class="label">Last Sync</span>
					<span class="value">{satcom.lastSync ? formatTime(satcom.lastSync) : 'Never'}</span>
				</div>
			</div>
		</section>

		<!-- Quick Actions -->
		<section class="card actions-card">
			<h2>Quick Actions</h2>
			<div class="actions-grid">
				<button class="action-button sos" on:click={() => {}}>
					<span class="icon">SOS</span>
					<span class="label">Emergency</span>
				</button>
				<button class="action-button" on:click={sendCheckIn}>
					<span class="icon">OK</span>
					<span class="label">Check In</span>
				</button>
				<button class="action-button" on:click={sendPositionReport}>
					<span class="icon">📍</span>
					<span class="label">Send Position</span>
				</button>
				<button class="action-button">
					<span class="icon">🌤️</span>
					<span class="label">Get Weather</span>
				</button>
			</div>
		</section>

		<!-- Compose Message -->
		<section class="card compose-card">
			<h2>Compose Message</h2>
			<div class="compose-form">
				<select bind:value={selectedContact}>
					<option value="">Select recipient...</option>
					{#each contacts as contact}
						<option value={contact.id}>{contact.name} ({contact.type})</option>
					{/each}
				</select>
				<textarea bind:value={newMessage} placeholder="Type your message (keep it short - satellite bandwidth is limited)"></textarea>
				<div class="compose-footer">
					<span class="char-count">{newMessage.length}/160 chars</span>
					<button class="send-button" on:click={sendMessage} disabled={!newMessage.trim() || !selectedContact}>
						Send ({Math.ceil(newMessage.length / 160)} credit{Math.ceil(newMessage.length / 160) !== 1 ? 's' : ''})
					</button>
				</div>
			</div>
		</section>

		<!-- Messages -->
		<section class="card messages-card">
			<h2>Messages</h2>
			<div class="messages-list">
				{#each messages as msg}
					<div class="message-bubble" class:outbound={msg.type === 'outbound'} class:inbound={msg.type === 'inbound'}>
						<div class="message-header">
							<span class="msg-contact">{msg.type === 'outbound' ? `To: ${msg.to}` : `From: ${msg.from}`}</span>
							<span class="msg-time">{formatTime(msg.timestamp)}</span>
						</div>
						<div class="message-text">{msg.text}</div>
						{#if msg.type === 'outbound'}
							<div class="message-status" style="color: {getStatusColor(msg.status)}">{msg.status}</div>
						{/if}
					</div>
				{/each}
				{#if messages.length === 0}
					<div class="no-messages">No messages yet</div>
				{/if}
			</div>
		</section>

		<!-- Contacts -->
		<section class="card contacts-card">
			<h2>Contacts</h2>
			<div class="contacts-list">
				{#each contacts as contact}
					<div class="contact-row">
						<span class="contact-name">{contact.name}</span>
						<span class="contact-type">{contact.type}</span>
						<button class="contact-action" on:click={() => selectedContact = contact.id}>Message</button>
					</div>
				{/each}
			</div>
		</section>
	</div>
</div>

<style>
	.satcom-page { padding: 1rem; max-width: 1400px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.connection-status { padding: 0.25rem 0.75rem; border-radius: 1rem; font-size: 0.875rem; background: var(--color-bg-secondary); }
	.connection-status.connected { color: var(--color-success); }

	.satcom-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Device Status */
	.device-status { display: flex; flex-direction: column; gap: 0.75rem; }
	.status-row { display: flex; align-items: center; gap: 0.5rem; }
	.status-row .label { width: 80px; color: var(--color-text-secondary); font-size: 0.875rem; }
	.status-row .value { font-family: monospace; }
	.signal { color: var(--color-success); letter-spacing: 2px; }
	.battery-indicator { flex: 1; height: 12px; background: var(--color-bg-tertiary); border-radius: 6px; overflow: hidden; margin-right: 0.5rem; }
	.battery-fill { height: 100%; background: var(--color-success); }

	/* Actions */
	.actions-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.5rem; }
	.action-button { padding: 1rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); border-radius: 0.5rem; cursor: pointer; text-align: center; }
	.action-button .icon { display: block; font-size: 1.5rem; margin-bottom: 0.25rem; }
	.action-button .label { font-size: 0.75rem; color: var(--color-text-secondary); }
	.action-button.sos { background: #ff0000; border-color: #ff0000; color: white; }
	.action-button.sos .label { color: white; }

	/* Compose */
	.compose-form { display: flex; flex-direction: column; gap: 0.75rem; }
	.compose-form select { padding: 0.5rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); color: var(--color-text-primary); border-radius: 0.25rem; }
	.compose-form textarea { padding: 0.5rem; border: 1px solid var(--color-border); background: var(--color-bg-primary); color: var(--color-text-primary); border-radius: 0.25rem; min-height: 80px; resize: vertical; }
	.compose-footer { display: flex; justify-content: space-between; align-items: center; }
	.char-count { font-size: 0.75rem; color: var(--color-text-secondary); }
	.send-button { padding: 0.5rem 1rem; background: var(--color-accent); color: white; border: none; border-radius: 0.25rem; cursor: pointer; }
	.send-button:disabled { opacity: 0.5; cursor: not-allowed; }

	/* Messages */
	.messages-list { max-height: 400px; overflow-y: auto; display: flex; flex-direction: column; gap: 0.75rem; }
	.message-bubble { padding: 0.75rem; border-radius: 0.5rem; max-width: 85%; }
	.message-bubble.outbound { background: var(--color-accent); color: white; align-self: flex-end; }
	.message-bubble.inbound { background: var(--color-bg-primary); align-self: flex-start; }
	.message-header { display: flex; justify-content: space-between; font-size: 0.75rem; opacity: 0.8; margin-bottom: 0.25rem; }
	.message-text { font-size: 0.875rem; }
	.message-status { font-size: 0.625rem; text-align: right; margin-top: 0.25rem; }
	.no-messages { text-align: center; padding: 2rem; color: var(--color-text-secondary); }

	/* Contacts */
	.contacts-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.contact-row { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.contact-name { flex: 1; font-weight: 500; }
	.contact-type { font-size: 0.75rem; color: var(--color-text-secondary); padding: 0.125rem 0.5rem; background: var(--color-bg-tertiary); border-radius: 0.25rem; }
	.contact-action { padding: 0.25rem 0.5rem; font-size: 0.75rem; border: 1px solid var(--color-border); background: transparent; color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }
</style>
