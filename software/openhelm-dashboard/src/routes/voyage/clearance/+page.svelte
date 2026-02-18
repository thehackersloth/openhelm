<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface Country {
		code: string;
		name: string;
		flag: string;
	}

	interface Port {
		id: string;
		name: string;
		country: string;
		lat: number;
		lon: number;
	}

	interface ClearanceDocument {
		id: string;
		type: 'zarpe' | 'crew_list' | 'ship_papers' | 'customs' | 'immigration' | 'health' | 'agriculture';
		name: string;
		status: 'valid' | 'expired' | 'pending' | 'not_required';
		expiryDate: Date | null;
		issuedBy: string;
		notes: string;
	}

	interface ClearanceEntry {
		id: string;
		type: 'arrival' | 'departure';
		port: Port;
		date: Date;
		completed: boolean;
		documents: string[];
		notes: string;
	}

	let vessel = {
		name: 'S/V Wanderer',
		flag: 'US',
		registration: 'US-12345678',
		hailingPort: 'Vineyard Haven, MA'
	};

	let currentCountry: Country = { code: 'US', name: 'United States', flag: '🇺🇸' };

	let documents: ClearanceDocument[] = [
		{
			id: '1',
			type: 'ship_papers',
			name: 'Certificate of Documentation',
			status: 'valid',
			expiryDate: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000),
			issuedBy: 'USCG',
			notes: ''
		},
		{
			id: '2',
			type: 'crew_list',
			name: 'Crew List',
			status: 'valid',
			expiryDate: null,
			issuedBy: 'Self',
			notes: '4 crew members'
		},
		{
			id: '3',
			type: 'zarpe',
			name: 'Zarpe (Departure Clearance)',
			status: 'pending',
			expiryDate: null,
			issuedBy: '',
			notes: 'Need to obtain before departure'
		},
		{
			id: '4',
			type: 'customs',
			name: 'Customs Decal',
			status: 'valid',
			expiryDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000),
			issuedBy: 'CBP',
			notes: 'SVRS enrolled'
		},
		{
			id: '5',
			type: 'health',
			name: 'Yellow Fever Certificates',
			status: 'not_required',
			expiryDate: null,
			issuedBy: '',
			notes: 'Required for some Caribbean islands'
		}
	];

	let clearanceHistory: ClearanceEntry[] = [
		{
			id: '1',
			type: 'departure',
			port: { id: 'bvi_rtvan', name: 'Road Town', country: 'BVI', lat: 18.4167, lon: -64.6167 },
			date: new Date(Date.now() - 172800000),
			completed: true,
			documents: ['zarpe', 'crew_list'],
			notes: 'Smooth clearance, $20 overtime fee'
		},
		{
			id: '2',
			type: 'arrival',
			port: { id: 'bvi_rtvan', name: 'Road Town', country: 'BVI', lat: 18.4167, lon: -64.6167 },
			date: new Date(Date.now() - 604800000),
			completed: true,
			documents: ['customs', 'immigration'],
			notes: 'Q flag cleared within 2 hours'
		}
	];

	let nextPort: Port | null = {
		id: 'ber_hamilton',
		name: 'Hamilton',
		country: 'Bermuda',
		lat: 32.2949,
		lon: -64.7830
	};

	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/clearance`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.documents) documents = data.documents;
				if (data.history) clearanceHistory = data.history;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
	}

	function formatRelativeDate(date: Date | null): string {
		if (!date) return '';
		const diff = date.getTime() - Date.now();
		const days = Math.round(diff / 86400000);
		if (days < 0) return `Expired ${Math.abs(days)}d ago`;
		if (days === 0) return 'Expires today';
		if (days < 30) return `Expires in ${days}d`;
		if (days < 365) return `Expires in ${Math.round(days / 30)}mo`;
		return `Expires in ${Math.round(days / 365)}y`;
	}

	function getStatusColor(status: string): string {
		switch (status) {
			case 'valid': return 'var(--color-success)';
			case 'expired': return 'var(--color-danger)';
			case 'pending': return 'var(--color-warning)';
			case 'not_required': return 'var(--color-text-secondary)';
			default: return 'var(--color-text-secondary)';
		}
	}

	function getDocumentIcon(type: string): string {
		switch (type) {
			case 'zarpe': return '📜';
			case 'crew_list': return '👥';
			case 'ship_papers': return '🚢';
			case 'customs': return '📦';
			case 'immigration': return '🛂';
			case 'health': return '💉';
			case 'agriculture': return '🌱';
			default: return '📄';
		}
	}

	function isExpiringSoon(date: Date | null): boolean {
		if (!date) return false;
		const days = (date.getTime() - Date.now()) / 86400000;
		return days > 0 && days < 30;
	}

	$: validDocs = documents.filter(d => d.status === 'valid').length;
	$: pendingDocs = documents.filter(d => d.status === 'pending').length;
	$: expiredDocs = documents.filter(d => d.status === 'expired').length;
</script>

<svelte:head>
	<title>Clearance Documents - OpenHelm</title>
</svelte:head>

<div class="clearance-page">
	<header>
		<h1>Clearance & Documents</h1>
		<div class="vessel-info">
			<span class="vessel-name">{vessel.name}</span>
			<span class="vessel-flag">🇺🇸 {vessel.flag}</span>
		</div>
	</header>

	<div class="clearance-grid">
		<!-- Status Overview -->
		<section class="card status-card">
			<h2>Document Status</h2>
			<div class="status-summary">
				<div class="status-item valid">
					<span class="count">{validDocs}</span>
					<span class="label">Valid</span>
				</div>
				<div class="status-item pending">
					<span class="count">{pendingDocs}</span>
					<span class="label">Pending</span>
				</div>
				<div class="status-item expired">
					<span class="count">{expiredDocs}</span>
					<span class="label">Expired</span>
				</div>
			</div>
		</section>

		<!-- Current Location -->
		<section class="card location-card">
			<h2>Current Status</h2>
			<div class="location-info">
				<div class="flag-large">{currentCountry.flag}</div>
				<div class="location-details">
					<span class="country-name">{currentCountry.name}</span>
					<span class="clearance-status cleared">Cleared In</span>
				</div>
			</div>
			{#if nextPort}
				<div class="next-port">
					<span class="label">Next Port</span>
					<span class="port-name">{nextPort.name}, {nextPort.country}</span>
				</div>
			{/if}
		</section>

		<!-- Q Flag Status -->
		<section class="card qflag-card">
			<h2>Q Flag</h2>
			<div class="qflag-display">
				<div class="flag-visual">🟨</div>
				<span class="flag-status">Not Required</span>
			</div>
			<p class="qflag-info">
				Hoist Q flag upon arrival at foreign port. Do not go ashore until cleared by officials.
			</p>
		</section>

		<!-- Documents List -->
		<section class="card documents-card">
			<h2>Ship's Papers & Clearance Documents</h2>
			<div class="documents-list">
				{#each documents as doc}
					<div class="document-row" class:expiring={isExpiringSoon(doc.expiryDate)}>
						<span class="doc-icon">{getDocumentIcon(doc.type)}</span>
						<div class="doc-info">
							<span class="doc-name">{doc.name}</span>
							{#if doc.issuedBy}
								<span class="doc-issuer">Issued by: {doc.issuedBy}</span>
							{/if}
							{#if doc.notes}
								<span class="doc-notes">{doc.notes}</span>
							{/if}
						</div>
						<div class="doc-status-col">
							<span class="doc-status" style="color: {getStatusColor(doc.status)}">{doc.status}</span>
							{#if doc.expiryDate}
								<span class="doc-expiry" class:warning={isExpiringSoon(doc.expiryDate)}>
									{formatRelativeDate(doc.expiryDate)}
								</span>
							{/if}
						</div>
					</div>
				{/each}
			</div>
			<button class="add-doc-btn">+ Add Document</button>
		</section>

		<!-- Country Requirements -->
		<section class="card requirements-card">
			<h2>Requirements for {nextPort?.country || 'Next Destination'}</h2>
			<div class="requirements-list">
				<div class="requirement-item">
					<span class="req-icon">✓</span>
					<span class="req-text">Valid passports for all crew (6mo validity)</span>
				</div>
				<div class="requirement-item">
					<span class="req-icon">✓</span>
					<span class="req-text">Ship's registration papers</span>
				</div>
				<div class="requirement-item">
					<span class="req-icon">✓</span>
					<span class="req-text">Crew list with passport numbers</span>
				</div>
				<div class="requirement-item">
					<span class="req-icon">⚠️</span>
					<span class="req-text">Clearance from last port (Zarpe)</span>
				</div>
				<div class="requirement-item">
					<span class="req-icon">ℹ️</span>
					<span class="req-text">Bermuda arrival card (fill online)</span>
				</div>
				<div class="requirement-item">
					<span class="req-icon">💰</span>
					<span class="req-text">Clearance fees ~$35 + cruising permit</span>
				</div>
			</div>
		</section>

		<!-- Clearance History -->
		<section class="card history-card">
			<h2>Clearance History</h2>
			<div class="history-list">
				{#each clearanceHistory as entry}
					<div class="history-row" class:arrival={entry.type === 'arrival'} class:departure={entry.type === 'departure'}>
						<div class="history-type">
							{entry.type === 'arrival' ? '↓' : '↑'}
						</div>
						<div class="history-info">
							<span class="history-port">{entry.port.name}, {entry.port.country}</span>
							<span class="history-date">{formatDate(entry.date)}</span>
						</div>
						<div class="history-docs">
							{#each entry.documents as docType}
								<span class="doc-chip">{getDocumentIcon(docType)}</span>
							{/each}
						</div>
						<span class="history-status" class:completed={entry.completed}>
							{entry.completed ? '✓' : '○'}
						</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Checklist -->
		<section class="card checklist-card">
			<h2>Pre-Departure Checklist</h2>
			<div class="checklist">
				<label><input type="checkbox" /> Clear out with customs</label>
				<label><input type="checkbox" /> Clear out with immigration</label>
				<label><input type="checkbox" /> Obtain zarpe/clearance papers</label>
				<label><input type="checkbox" /> Submit eAPIS (if US-bound)</label>
				<label><input type="checkbox" /> Update crew list</label>
				<label><input type="checkbox" /> Check visa requirements</label>
				<label><input type="checkbox" /> File float plan</label>
				<label><input type="checkbox" /> Notify marina/authorities</label>
			</div>
		</section>
	</div>
</div>

<style>
	.clearance-page { padding: 1rem; max-width: 1400px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.vessel-info { display: flex; align-items: center; gap: 1rem; }
	.vessel-name { font-weight: 500; }
	.vessel-flag { font-size: 0.875rem; color: var(--color-text-secondary); }

	.clearance-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Status */
	.status-summary { display: flex; justify-content: space-around; }
	.status-item { display: flex; flex-direction: column; align-items: center; padding: 0.75rem; }
	.status-item .count { font-size: 2rem; font-weight: bold; }
	.status-item .label { font-size: 0.75rem; color: var(--color-text-secondary); }
	.status-item.valid .count { color: var(--color-success); }
	.status-item.pending .count { color: var(--color-warning); }
	.status-item.expired .count { color: var(--color-danger); }

	/* Location */
	.location-info { display: flex; align-items: center; gap: 1rem; margin-bottom: 1rem; }
	.flag-large { font-size: 3rem; }
	.location-details { display: flex; flex-direction: column; }
	.country-name { font-size: 1.25rem; font-weight: 500; }
	.clearance-status.cleared { color: var(--color-success); font-size: 0.875rem; }
	.next-port { padding: 0.75rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.next-port .label { display: block; font-size: 0.75rem; color: var(--color-text-secondary); }
	.port-name { font-weight: 500; }

	/* Q Flag */
	.qflag-display { display: flex; align-items: center; gap: 1rem; margin-bottom: 1rem; }
	.flag-visual { font-size: 2.5rem; }
	.flag-status { font-weight: 500; color: var(--color-text-secondary); }
	.qflag-info { font-size: 0.75rem; color: var(--color-text-secondary); margin: 0; }

	/* Documents */
	.documents-card { grid-column: span 2; }
	.documents-list { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.document-row { display: grid; grid-template-columns: 40px 1fr 120px; gap: 0.75rem; padding: 0.75rem; background: var(--color-bg-primary); border-radius: 0.25rem; align-items: center; }
	.document-row.expiring { border-left: 3px solid var(--color-warning); }
	.doc-icon { font-size: 1.5rem; }
	.doc-info { display: flex; flex-direction: column; }
	.doc-name { font-weight: 500; }
	.doc-issuer, .doc-notes { font-size: 0.75rem; color: var(--color-text-secondary); }
	.doc-status-col { display: flex; flex-direction: column; align-items: flex-end; }
	.doc-status { text-transform: capitalize; font-size: 0.875rem; font-weight: 500; }
	.doc-expiry { font-size: 0.75rem; color: var(--color-text-secondary); }
	.doc-expiry.warning { color: var(--color-warning); }
	.add-doc-btn { width: 100%; padding: 0.75rem; background: var(--color-bg-primary); border: 1px dashed var(--color-border); color: var(--color-text-secondary); border-radius: 0.25rem; cursor: pointer; }

	/* Requirements */
	.requirements-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.requirement-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; font-size: 0.875rem; }
	.req-icon { font-size: 1rem; }

	/* History */
	.history-card { grid-column: span 2; }
	.history-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.history-row { display: grid; grid-template-columns: 30px 1fr auto 30px; gap: 0.75rem; padding: 0.75rem; background: var(--color-bg-primary); border-radius: 0.25rem; align-items: center; }
	.history-type { font-size: 1.25rem; text-align: center; }
	.history-row.arrival .history-type { color: var(--color-success); }
	.history-row.departure .history-type { color: var(--color-accent); }
	.history-info { display: flex; flex-direction: column; }
	.history-port { font-weight: 500; }
	.history-date { font-size: 0.75rem; color: var(--color-text-secondary); }
	.history-docs { display: flex; gap: 0.25rem; }
	.doc-chip { font-size: 1rem; }
	.history-status { font-size: 1rem; color: var(--color-text-secondary); }
	.history-status.completed { color: var(--color-success); }

	/* Checklist */
	.checklist { display: flex; flex-direction: column; gap: 0.5rem; }
	.checklist label { display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; cursor: pointer; font-size: 0.875rem; }
	.checklist input[type="checkbox"] { width: 18px; height: 18px; }

	@media (max-width: 1000px) {
		.clearance-grid { grid-template-columns: 1fr 1fr; }
		.documents-card, .history-card { grid-column: span 2; }
	}
	@media (max-width: 700px) {
		.clearance-grid { grid-template-columns: 1fr; }
		.documents-card, .history-card { grid-column: span 1; }
	}
</style>
