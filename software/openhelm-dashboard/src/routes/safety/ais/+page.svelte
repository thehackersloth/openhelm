<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { aisTargets, position } from '$lib/stores/signalk.js';

	interface AISTarget {
		mmsi: string;
		name: string;
		callsign: string;
		type: string;
		typeCode: number;
		lat: number;
		lon: number;
		cog: number;
		sog: number;
		heading: number;
		destination: string;
		eta: string;
		distance: number;
		bearing: number;
		cpa: number;
		tcpa: number;
		status: string;
		lastUpdate: number;
	}

	let targets: AISTarget[] = [];
	let selectedTarget: AISTarget | null = null;
	let sortBy = 'distance';
	let filterType = 'all';
	let showDangerZone = true;
	let cpaThreshold = 0.5; // nautical miles
	let tcpaThreshold = 10; // minutes

	// Calculate distance between two points in nautical miles
	function calculateDistance(lat1: number, lon1: number, lat2: number, lon2: number): number {
		const R = 3440.065; // Earth radius in nautical miles
		const dLat = (lat2 - lat1) * Math.PI / 180;
		const dLon = (lon2 - lon1) * Math.PI / 180;
		const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
			Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
			Math.sin(dLon/2) * Math.sin(dLon/2);
		const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
		return R * c;
	}

	// Calculate bearing from point 1 to point 2
	function calculateBearing(lat1: number, lon1: number, lat2: number, lon2: number): number {
		const dLon = (lon2 - lon1) * Math.PI / 180;
		const y = Math.sin(dLon) * Math.cos(lat2 * Math.PI / 180);
		const x = Math.cos(lat1 * Math.PI / 180) * Math.sin(lat2 * Math.PI / 180) -
			Math.sin(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) * Math.cos(dLon);
		return ((Math.atan2(y, x) * 180 / Math.PI) + 360) % 360;
	}

	// Get vessel type from ship type code
	function getVesselType(shipType: number | undefined): { type: string; typeCode: number } {
		const code = shipType || 0;
		if (code >= 70 && code <= 79) return { type: 'Cargo', typeCode: code };
		if (code >= 80 && code <= 89) return { type: 'Tanker', typeCode: code };
		if (code >= 30 && code <= 39) return { type: 'Fishing', typeCode: code };
		if (code >= 50 && code <= 59) return { type: 'Pilot vessel', typeCode: code };
		if (code === 36 || code === 37) return { type: 'Sailing', typeCode: code };
		if (code >= 60 && code <= 69) return { type: 'Passenger', typeCode: code };
		return { type: 'Vessel', typeCode: code };
	}

	// Subscribe to AIS targets from Signal K
	const unsubscribe = aisTargets.subscribe(targetsMap => {
		const ownLat = $position.lat || 0;
		const ownLon = $position.lon || 0;

		targets = Array.from(targetsMap.values()).map(t => {
			const { type, typeCode } = getVesselType(t.shipType);
			const distance = (t.lat && t.lon && ownLat && ownLon)
				? calculateDistance(ownLat, ownLon, t.lat, t.lon)
				: 0;
			const bearing = (t.lat && t.lon && ownLat && ownLon)
				? calculateBearing(ownLat, ownLon, t.lat, t.lon)
				: 0;

			return {
				mmsi: t.mmsi || 'Unknown',
				name: t.name || `MMSI ${t.mmsi}`,
				callsign: t.callsign || '',
				type,
				typeCode,
				lat: t.lat || 0,
				lon: t.lon || 0,
				cog: t.cog || 0,
				sog: t.sog || 0,
				heading: t.heading || t.cog || 0,
				destination: t.destination || '',
				eta: t.eta || '',
				distance,
				bearing,
				cpa: t.cpa || distance * 0.5, // Estimate if not available
				tcpa: t.tcpa || (distance / Math.max(t.sog || 1, 0.1)) * 60, // Estimate in minutes
				status: t.navStatus || 'Under way',
				lastUpdate: t.lastUpdate?.getTime() || Date.now()
			};
		});
	});

	onDestroy(() => {
		unsubscribe();
	});

	function getVesselTypeIcon(typeCode: number): string {
		if (typeCode >= 70 && typeCode <= 79) return 'cargo';
		if (typeCode >= 80 && typeCode <= 89) return 'tanker';
		if (typeCode >= 30 && typeCode <= 39) return 'fishing';
		if (typeCode >= 50 && typeCode <= 59) return 'special';
		if (typeCode === 36 || typeCode === 37) return 'sailing';
		return 'vessel';
	}

	function isDangerous(target: AISTarget): boolean {
		return target.cpa < cpaThreshold && target.tcpa < tcpaThreshold && target.tcpa > 0;
	}

	function getStatusColor(target: AISTarget): string {
		if (isDangerous(target)) return 'danger';
		if (target.cpa < cpaThreshold * 2) return 'warning';
		return 'normal';
	}

	function formatTime(timestamp: number): string {
		const seconds = Math.floor((Date.now() - timestamp) / 1000);
		if (seconds < 60) return `${seconds}s ago`;
		return `${Math.floor(seconds / 60)}m ago`;
	}

	function selectTarget(target: AISTarget) {
		selectedTarget = selectedTarget?.mmsi === target.mmsi ? null : target;
	}

	$: filteredTargets = targets
		.filter(t => filterType === 'all' || t.type.toLowerCase().includes(filterType))
		.sort((a, b) => {
			if (sortBy === 'distance') return a.distance - b.distance;
			if (sortBy === 'cpa') return a.cpa - b.cpa;
			if (sortBy === 'name') return a.name.localeCompare(b.name);
			return 0;
		});

	$: dangerousTargets = targets.filter(isDangerous);
</script>

<svelte:head>
	<title>AIS Targets - OpenHelm</title>
</svelte:head>

<div class="ais-page">
	<header class="page-header">
		<div class="title-section">
			<h1>AIS Targets</h1>
			<span class="target-count">{targets.length} targets in range</span>
		</div>
		<div class="controls">
			<select bind:value={sortBy} class="control-select">
				<option value="distance">Sort by Distance</option>
				<option value="cpa">Sort by CPA</option>
				<option value="name">Sort by Name</option>
			</select>
			<select bind:value={filterType} class="control-select">
				<option value="all">All Types</option>
				<option value="cargo">Cargo</option>
				<option value="tanker">Tanker</option>
				<option value="fishing">Fishing</option>
				<option value="sailing">Sailing</option>
			</select>
		</div>
	</header>

	{#if dangerousTargets.length > 0}
		<div class="danger-alert">
			<div class="alert-icon">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path>
					<line x1="12" y1="9" x2="12" y2="13"></line>
					<line x1="12" y1="17" x2="12.01" y2="17"></line>
				</svg>
			</div>
			<div class="alert-content">
				<strong>CPA Warning!</strong>
				<span>{dangerousTargets.length} vessel(s) approaching within {cpaThreshold} NM</span>
			</div>
		</div>
	{/if}

	<div class="content-grid">
		<div class="targets-list">
			<div class="list-header">
				<span class="col-vessel">Vessel</span>
				<span class="col-distance">Distance</span>
				<span class="col-cpa">CPA/TCPA</span>
				<span class="col-speed">COG/SOG</span>
			</div>

			{#each filteredTargets as target}
				<button
					class="target-row"
					class:selected={selectedTarget?.mmsi === target.mmsi}
					class:danger={isDangerous(target)}
					class:warning={getStatusColor(target) === 'warning'}
					on:click={() => selectTarget(target)}
				>
					<div class="col-vessel">
						<div class="vessel-icon {getVesselTypeIcon(target.typeCode)}">
							<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
								<path d="M12 2L2 7l10 5 10-5-10-5z"></path>
								<path d="M2 17l10 5 10-5"></path>
								<path d="M2 12l10 5 10-5"></path>
							</svg>
						</div>
						<div class="vessel-info">
							<span class="vessel-name">{target.name}</span>
							<span class="vessel-type">{target.type} | {target.callsign}</span>
						</div>
					</div>
					<div class="col-distance">
						<span class="value">{target.distance.toFixed(1)}</span>
						<span class="unit">NM</span>
						<span class="bearing">{Math.round(target.bearing)}°</span>
					</div>
					<div class="col-cpa">
						<span class="cpa-value" class:critical={target.cpa < cpaThreshold}>{target.cpa.toFixed(2)} NM</span>
						<span class="tcpa-value">{target.tcpa} min</span>
					</div>
					<div class="col-speed">
						<span class="cog">{Math.round(target.cog)}°</span>
						<span class="sog">{target.sog.toFixed(1)} kts</span>
					</div>
					<div class="update-time">{formatTime(target.lastUpdate)}</div>
				</button>
			{/each}
		</div>

		{#if selectedTarget}
			<div class="target-details card">
				<div class="details-header">
					<h2>{selectedTarget.name}</h2>
					<button class="close-btn" on:click={() => selectedTarget = null}>
						<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<line x1="18" y1="6" x2="6" y2="18"></line>
							<line x1="6" y1="6" x2="18" y2="18"></line>
						</svg>
					</button>
				</div>

				<div class="details-grid">
					<div class="detail-section">
						<h3>Identification</h3>
						<div class="detail-row">
							<span class="label">MMSI</span>
							<span class="value">{selectedTarget.mmsi}</span>
						</div>
						<div class="detail-row">
							<span class="label">Call Sign</span>
							<span class="value">{selectedTarget.callsign}</span>
						</div>
						<div class="detail-row">
							<span class="label">Type</span>
							<span class="value">{selectedTarget.type}</span>
						</div>
						<div class="detail-row">
							<span class="label">Status</span>
							<span class="value">{selectedTarget.status}</span>
						</div>
					</div>

					<div class="detail-section">
						<h3>Position & Motion</h3>
						<div class="detail-row">
							<span class="label">Position</span>
							<span class="value">{selectedTarget.lat.toFixed(4)}°N, {Math.abs(selectedTarget.lon).toFixed(4)}°W</span>
						</div>
						<div class="detail-row">
							<span class="label">COG/SOG</span>
							<span class="value">{Math.round(selectedTarget.cog)}° / {selectedTarget.sog.toFixed(1)} kts</span>
						</div>
						<div class="detail-row">
							<span class="label">Heading</span>
							<span class="value">{Math.round(selectedTarget.heading)}°</span>
						</div>
					</div>

					<div class="detail-section">
						<h3>Collision Risk</h3>
						<div class="detail-row" class:critical={selectedTarget.cpa < cpaThreshold}>
							<span class="label">CPA</span>
							<span class="value highlight">{selectedTarget.cpa.toFixed(2)} NM</span>
						</div>
						<div class="detail-row" class:critical={selectedTarget.tcpa < tcpaThreshold && selectedTarget.tcpa > 0}>
							<span class="label">TCPA</span>
							<span class="value highlight">{selectedTarget.tcpa} min</span>
						</div>
						<div class="detail-row">
							<span class="label">Distance</span>
							<span class="value">{selectedTarget.distance.toFixed(2)} NM</span>
						</div>
						<div class="detail-row">
							<span class="label">Bearing</span>
							<span class="value">{Math.round(selectedTarget.bearing)}°</span>
						</div>
					</div>

					<div class="detail-section">
						<h3>Voyage</h3>
						<div class="detail-row">
							<span class="label">Destination</span>
							<span class="value">{selectedTarget.destination || 'Not available'}</span>
						</div>
						<div class="detail-row">
							<span class="label">ETA</span>
							<span class="value">{selectedTarget.eta || 'Not available'}</span>
						</div>
					</div>
				</div>

				<div class="details-actions">
					<button class="btn btn-primary">
						<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<circle cx="12" cy="12" r="10"></circle>
							<line x1="22" y1="12" x2="18" y2="12"></line>
							<line x1="6" y1="12" x2="2" y2="12"></line>
							<line x1="12" y1="6" x2="12" y2="2"></line>
							<line x1="12" y1="22" x2="12" y2="18"></line>
						</svg>
						Track on Chart
					</button>
					<button class="btn">
						<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"></path>
						</svg>
						Call VHF
					</button>
					<button class="btn">
						<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path>
							<line x1="12" y1="9" x2="12" y2="13"></line>
							<line x1="12" y1="17" x2="12.01" y2="17"></line>
						</svg>
						Set Alert
					</button>
				</div>
			</div>
		{/if}
	</div>
</div>

<style>
	.ais-page {
		display: flex;
		flex-direction: column;
		gap: 1rem;
		height: 100%;
	}

	.page-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		flex-wrap: wrap;
		gap: 1rem;
	}

	.title-section h1 {
		font-size: 1.25rem;
		font-weight: 600;
		margin: 0;
	}

	.target-count {
		font-size: 0.875rem;
		color: var(--color-text-muted);
	}

	.controls {
		display: flex;
		gap: 0.5rem;
	}

	.control-select {
		padding: 0.5rem 1rem;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-sm);
		color: var(--color-text-primary);
		font-size: 0.875rem;
	}

	.danger-alert {
		display: flex;
		align-items: center;
		gap: 1rem;
		padding: 1rem;
		background-color: rgba(248, 81, 73, 0.15);
		border: 1px solid var(--color-danger);
		border-radius: var(--radius-md);
		animation: pulse-border 2s infinite;
	}

	@keyframes pulse-border {
		0%, 100% { border-color: var(--color-danger); }
		50% { border-color: rgba(248, 81, 73, 0.5); }
	}

	.alert-icon {
		color: var(--color-danger);
	}

	.alert-content strong {
		color: var(--color-danger);
	}

	.content-grid {
		display: grid;
		grid-template-columns: 1fr;
		gap: 1rem;
		flex: 1;
		min-height: 0;
	}

	@media (min-width: 1024px) {
		.content-grid {
			grid-template-columns: 1fr 400px;
		}
	}

	.targets-list {
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		overflow: auto;
	}

	.list-header {
		display: grid;
		grid-template-columns: 2fr 1fr 1fr 1fr 80px;
		gap: 0.5rem;
		padding: 0.75rem 1rem;
		background-color: var(--color-bg-secondary);
		border-bottom: 1px solid var(--color-border);
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--color-text-muted);
		text-transform: uppercase;
		position: sticky;
		top: 0;
	}

	.target-row {
		display: grid;
		grid-template-columns: 2fr 1fr 1fr 1fr 80px;
		gap: 0.5rem;
		padding: 0.75rem 1rem;
		border: none;
		border-bottom: 1px solid var(--color-border);
		background: none;
		text-align: left;
		cursor: pointer;
		width: 100%;
		transition: background-color 0.15s ease;
	}

	.target-row:hover {
		background-color: var(--color-bg-hover);
	}

	.target-row.selected {
		background-color: rgba(88, 166, 255, 0.1);
		border-left: 3px solid var(--color-accent);
	}

	.target-row.danger {
		background-color: rgba(248, 81, 73, 0.1);
	}

	.target-row.warning {
		background-color: rgba(210, 153, 34, 0.1);
	}

	.col-vessel {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.vessel-icon {
		width: 36px;
		height: 36px;
		display: flex;
		align-items: center;
		justify-content: center;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
		color: var(--color-text-muted);
	}

	.vessel-icon.cargo { color: #3b82f6; }
	.vessel-icon.tanker { color: #f59e0b; }
	.vessel-icon.fishing { color: #10b981; }
	.vessel-icon.sailing { color: #8b5cf6; }
	.vessel-icon.special { color: #ec4899; }

	.vessel-info {
		display: flex;
		flex-direction: column;
	}

	.vessel-name {
		font-weight: 600;
		font-size: 0.875rem;
		color: var(--color-text-primary);
	}

	.vessel-type {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.col-distance, .col-cpa, .col-speed {
		display: flex;
		flex-direction: column;
		justify-content: center;
	}

	.col-distance .value {
		font-family: var(--font-mono);
		font-size: 1rem;
		font-weight: 600;
		color: var(--color-text-primary);
	}

	.col-distance .unit {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.col-distance .bearing {
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.cpa-value {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		color: var(--color-text-primary);
	}

	.cpa-value.critical {
		color: var(--color-danger);
		font-weight: 600;
	}

	.tcpa-value {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.cog, .sog {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		color: var(--color-text-secondary);
	}

	.update-time {
		display: flex;
		align-items: center;
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.target-details {
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		padding: 1rem;
	}

	.details-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1rem;
		padding-bottom: 0.75rem;
		border-bottom: 1px solid var(--color-border);
	}

	.details-header h2 {
		font-size: 1.125rem;
		font-weight: 600;
		margin: 0;
	}

	.close-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		background: none;
		border: none;
		color: var(--color-text-muted);
		border-radius: var(--radius-sm);
		cursor: pointer;
	}

	.close-btn:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.details-grid {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.detail-section h3 {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--color-text-muted);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		margin-bottom: 0.5rem;
	}

	.detail-row {
		display: flex;
		justify-content: space-between;
		padding: 0.375rem 0;
		font-size: 0.875rem;
	}

	.detail-row.critical {
		color: var(--color-danger);
	}

	.detail-row .label {
		color: var(--color-text-muted);
	}

	.detail-row .value {
		font-family: var(--font-mono);
		color: var(--color-text-primary);
	}

	.detail-row .value.highlight {
		font-weight: 600;
	}

	.details-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 1.25rem;
		padding-top: 1rem;
		border-top: 1px solid var(--color-border);
	}

	.btn {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.5rem 1rem;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-sm);
		color: var(--color-text-primary);
		font-size: 0.875rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn:hover {
		background-color: var(--color-bg-hover);
	}

	.btn-primary {
		background-color: var(--color-accent);
		border-color: var(--color-accent);
		color: white;
	}

	.btn-primary:hover {
		background-color: var(--color-accent-hover);
	}
</style>
