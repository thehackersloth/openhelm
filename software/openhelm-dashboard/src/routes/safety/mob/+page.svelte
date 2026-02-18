<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface MobEvent {
		id: string;
		timestamp: Date;
		position: { lat: number; lon: number };
		bearing: number;
		distance: number;
		status: 'active' | 'rescued' | 'cancelled';
		windDir: number;
		windSpeed: number;
		currentDir: number;
		currentSpeed: number;
	}

	interface VesselState {
		position: { lat: number; lon: number };
		heading: number;
		speed: number;
		cog: number;
	}

	let mobActive = false;
	let currentMob: MobEvent | null = null;
	let mobHistory: MobEvent[] = [];
	let vessel: VesselState = {
		position: { lat: 41.5236, lon: -70.6711 },
		heading: 45,
		speed: 6.2,
		cog: 48
	};

	let searchPattern: 'williamson' | 'expanding_square' | 'sector' = 'williamson';
	let elapsedTime = 0;
	let timerInterval: number | null = null;

	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => {
		ws?.close();
		if (timerInterval) clearInterval(timerInterval);
	});

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/mob`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.mob) {
					currentMob = data.mob;
					mobActive = data.mob.status === 'active';
				}
				if (data.vessel) vessel = data.vessel;
				if (data.history) mobHistory = data.history;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function triggerMob() {
		const mob: MobEvent = {
			id: Date.now().toString(),
			timestamp: new Date(),
			position: { ...vessel.position },
			bearing: 0,
			distance: 0,
			status: 'active',
			windDir: 225,
			windSpeed: 15,
			currentDir: 45,
			currentSpeed: 0.8
		};
		currentMob = mob;
		mobActive = true;
		elapsedTime = 0;

		if (timerInterval) clearInterval(timerInterval);
		timerInterval = setInterval(() => {
			elapsedTime++;
		}, 1000) as unknown as number;

		ws?.send(JSON.stringify({ action: 'triggerMob', mob }));
	}

	function cancelMob() {
		if (!currentMob) return;
		currentMob = { ...currentMob, status: 'cancelled' };
		mobActive = false;
		if (timerInterval) clearInterval(timerInterval);
		ws?.send(JSON.stringify({ action: 'cancelMob', mobId: currentMob.id }));
	}

	function markRescued() {
		if (!currentMob) return;
		currentMob = { ...currentMob, status: 'rescued' };
		mobActive = false;
		if (timerInterval) clearInterval(timerInterval);
		ws?.send(JSON.stringify({ action: 'rescued', mobId: currentMob.id }));
	}

	function returnToMob() {
		ws?.send(JSON.stringify({ action: 'navigate', pattern: searchPattern }));
	}

	function formatCoord(lat: number, lon: number): string {
		const latDir = lat >= 0 ? 'N' : 'S';
		const lonDir = lon >= 0 ? 'E' : 'W';
		const latDeg = Math.floor(Math.abs(lat));
		const latMin = ((Math.abs(lat) - latDeg) * 60).toFixed(3);
		const lonDeg = Math.floor(Math.abs(lon));
		const lonMin = ((Math.abs(lon) - lonDeg) * 60).toFixed(3);
		return `${latDeg}°${latMin}'${latDir} ${lonDeg}°${lonMin}'${lonDir}`;
	}

	function formatElapsed(seconds: number): string {
		const h = Math.floor(seconds / 3600);
		const m = Math.floor((seconds % 3600) / 60);
		const s = seconds % 60;
		return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
	}

	$: if (currentMob && mobActive) {
		const latDiff = vessel.position.lat - currentMob.position.lat;
		const lonDiff = vessel.position.lon - currentMob.position.lon;
		currentMob.distance = Math.sqrt(latDiff * latDiff + lonDiff * lonDiff) * 60;
		currentMob.bearing = (Math.atan2(lonDiff, latDiff) * 180 / Math.PI + 360) % 360;
	}
</script>

<svelte:head>
	<title>Man Overboard - OpenHelm</title>
</svelte:head>

<div class="mob-page" class:active={mobActive}>
	{#if !mobActive}
		<!-- Standby Mode -->
		<div class="standby-mode">
			<h1>Man Overboard</h1>
			<p class="standby-message">System ready. Press button or dedicated MOB hardware switch to mark position.</p>

			<button class="mob-trigger" on:click={triggerMob}>
				<span class="icon">⚠️</span>
				<span class="text">MOB</span>
				<span class="subtext">Press to mark position</span>
			</button>

			{#if mobHistory.length > 0}
				<section class="card history-card">
					<h2>Recent Events</h2>
					<div class="history-list">
						{#each mobHistory.slice(0, 5) as event}
							<div class="history-row" class:rescued={event.status === 'rescued'} class:cancelled={event.status === 'cancelled'}>
								<span class="history-time">{formatTime(event.timestamp)}</span>
								<span class="history-pos">{formatCoord(event.position.lat, event.position.lon)}</span>
								<span class="history-status">{event.status}</span>
							</div>
						{/each}
					</div>
				</section>
			{/if}

			<section class="card drill-card">
				<h2>MOB Drill</h2>
				<p>Practice your MOB procedure regularly. Recommended monthly drills.</p>
				<button class="drill-btn" on:click={triggerMob}>Start Drill</button>
			</section>
		</div>
	{:else if currentMob}
		<!-- Active MOB -->
		<div class="active-mode">
			<header class="mob-header">
				<div class="mob-alert">
					<span class="alert-icon">🚨</span>
					<span class="alert-text">MAN OVERBOARD</span>
				</div>
				<div class="elapsed-time">{formatElapsed(elapsedTime)}</div>
			</header>

			<div class="mob-grid">
				<!-- MOB Position -->
				<section class="card mob-position-card">
					<h2>MOB Position</h2>
					<div class="position-display">
						<span class="coords">{formatCoord(currentMob.position.lat, currentMob.position.lon)}</span>
						<span class="timestamp">Marked at {formatTime(currentMob.timestamp)}</span>
					</div>
					<div class="relative-position">
						<div class="bearing-display">
							<div class="compass">
								<div class="compass-needle" style="transform: rotate({currentMob.bearing}deg)"></div>
								<div class="compass-label">N</div>
							</div>
							<div class="bearing-info">
								<span class="bearing">{currentMob.bearing.toFixed(0)}°</span>
								<span class="distance">{currentMob.distance.toFixed(2)} nm</span>
							</div>
						</div>
					</div>
				</section>

				<!-- Navigation -->
				<section class="card nav-card">
					<h2>Return to MOB</h2>
					<div class="search-patterns">
						<button class:selected={searchPattern === 'williamson'} on:click={() => searchPattern = 'williamson'}>
							<span class="pattern-name">Williamson Turn</span>
							<span class="pattern-desc">Best for immediate recovery</span>
						</button>
						<button class:selected={searchPattern === 'expanding_square'} on:click={() => searchPattern = 'expanding_square'}>
							<span class="pattern-name">Expanding Square</span>
							<span class="pattern-desc">Systematic search pattern</span>
						</button>
						<button class:selected={searchPattern === 'sector'} on:click={() => searchPattern = 'sector'}>
							<span class="pattern-name">Sector Search</span>
							<span class="pattern-desc">Known position, limited area</span>
						</button>
					</div>
					<button class="navigate-btn" on:click={returnToMob}>
						Navigate to MOB
					</button>
				</section>

				<!-- Drift Calculation -->
				<section class="card drift-card">
					<h2>Estimated Drift</h2>
					<div class="drift-factors">
						<div class="factor">
							<span class="factor-label">Wind</span>
							<span class="factor-value">{currentMob.windSpeed} kt @ {currentMob.windDir}°</span>
						</div>
						<div class="factor">
							<span class="factor-label">Current</span>
							<span class="factor-value">{currentMob.currentSpeed} kt @ {currentMob.currentDir}°</span>
						</div>
						<div class="factor">
							<span class="factor-label">Leeway Est.</span>
							<span class="factor-value">~{(currentMob.windSpeed * 0.02).toFixed(1)} kt</span>
						</div>
					</div>
					<div class="drift-estimate">
						<span class="label">Probable Position Drift</span>
						<span class="value">{(elapsedTime / 60 * 0.5).toFixed(1)} nm in {Math.floor(elapsedTime / 60)} min</span>
					</div>
				</section>

				<!-- Vessel Status -->
				<section class="card vessel-card">
					<h2>Vessel Status</h2>
					<div class="vessel-info">
						<div class="info-row">
							<span class="label">Position</span>
							<span class="value">{formatCoord(vessel.position.lat, vessel.position.lon)}</span>
						</div>
						<div class="info-row">
							<span class="label">Heading</span>
							<span class="value">{vessel.heading}°</span>
						</div>
						<div class="info-row">
							<span class="label">Speed</span>
							<span class="value">{vessel.speed.toFixed(1)} kt</span>
						</div>
						<div class="info-row">
							<span class="label">COG</span>
							<span class="value">{vessel.cog}°</span>
						</div>
					</div>
				</section>

				<!-- Actions -->
				<section class="card actions-card">
					<h2>Actions</h2>
					<div class="action-buttons">
						<button class="action-btn rescued" on:click={markRescued}>
							<span class="icon">✓</span>
							<span class="text">Person Rescued</span>
						</button>
						<button class="action-btn alert">
							<span class="icon">📻</span>
							<span class="text">DSC Distress</span>
						</button>
						<button class="action-btn alert">
							<span class="icon">🆘</span>
							<span class="text">EPIRB Activate</span>
						</button>
						<button class="action-btn cancel" on:click={cancelMob}>
							<span class="icon">✕</span>
							<span class="text">Cancel MOB</span>
						</button>
					</div>
				</section>

				<!-- Checklist -->
				<section class="card checklist-card">
					<h2>MOB Checklist</h2>
					<div class="checklist">
						<label><input type="checkbox" /> Shout "MAN OVERBOARD"</label>
						<label><input type="checkbox" /> Point at person in water</label>
						<label><input type="checkbox" /> Throw flotation device</label>
						<label><input type="checkbox" /> Assign dedicated spotter</label>
						<label><input type="checkbox" /> Start engine (if under sail)</label>
						<label><input type="checkbox" /> Execute Williamson turn</label>
						<label><input type="checkbox" /> Call Coast Guard Ch 16</label>
						<label><input type="checkbox" /> Prepare recovery gear</label>
					</div>
				</section>
			</div>
		</div>
	{/if}
</div>

<style>
	.mob-page { padding: 1rem; max-width: 1400px; margin: 0 auto; min-height: 100vh; }
	.mob-page.active { background: linear-gradient(180deg, #220000 0%, #110000 100%); }

	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	/* Standby Mode */
	.standby-mode { display: flex; flex-direction: column; align-items: center; padding: 2rem; }
	.standby-message { color: var(--color-text-secondary); margin: 1rem 0 2rem; }

	.mob-trigger { width: 200px; height: 200px; border-radius: 50%; background: linear-gradient(180deg, #ff4444 0%, #cc0000 100%); border: 4px solid #ff6666; color: white; cursor: pointer; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 0.5rem; box-shadow: 0 4px 20px rgba(255, 0, 0, 0.3); transition: transform 0.1s; }
	.mob-trigger:hover { transform: scale(1.02); }
	.mob-trigger:active { transform: scale(0.98); }
	.mob-trigger .icon { font-size: 2rem; }
	.mob-trigger .text { font-size: 2rem; font-weight: bold; }
	.mob-trigger .subtext { font-size: 0.75rem; opacity: 0.8; }

	.history-card, .drill-card { width: 100%; max-width: 500px; margin-top: 2rem; background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }
	.history-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.history-row { display: grid; grid-template-columns: 80px 1fr 80px; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; font-size: 0.875rem; }
	.history-row.rescued { border-left: 3px solid var(--color-success); }
	.history-row.cancelled { border-left: 3px solid var(--color-text-secondary); opacity: 0.6; }
	.history-status { text-transform: capitalize; text-align: right; }

	.drill-card p { font-size: 0.875rem; color: var(--color-text-secondary); margin-bottom: 1rem; }
	.drill-btn { width: 100%; padding: 0.75rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }

	/* Active Mode */
	.mob-header { display: flex; justify-content: space-between; align-items: center; padding: 1rem; background: #ff0000; border-radius: 0.5rem; margin-bottom: 1rem; animation: pulse-alert 1s infinite; }
	@keyframes pulse-alert { 0%, 100% { opacity: 1; } 50% { opacity: 0.8; } }
	.mob-alert { display: flex; align-items: center; gap: 1rem; }
	.alert-icon { font-size: 2rem; }
	.alert-text { font-size: 1.5rem; font-weight: bold; color: white; }
	.elapsed-time { font-size: 2rem; font-weight: bold; font-family: monospace; color: white; }

	.mob-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* MOB Position */
	.position-display { text-align: center; margin-bottom: 1rem; }
	.coords { display: block; font-size: 1.25rem; font-family: monospace; font-weight: bold; }
	.timestamp { font-size: 0.75rem; color: var(--color-text-secondary); }
	.bearing-display { display: flex; align-items: center; gap: 1rem; justify-content: center; }
	.compass { width: 80px; height: 80px; border-radius: 50%; border: 2px solid var(--color-border); position: relative; background: var(--color-bg-primary); }
	.compass-needle { position: absolute; top: 50%; left: 50%; width: 4px; height: 35px; background: linear-gradient(to top, var(--color-danger) 50%, var(--color-bg-tertiary) 50%); transform-origin: center bottom; margin-left: -2px; margin-top: -35px; }
	.compass-label { position: absolute; top: 5px; left: 50%; transform: translateX(-50%); font-size: 0.625rem; color: var(--color-text-secondary); }
	.bearing-info { display: flex; flex-direction: column; }
	.bearing-info .bearing { font-size: 1.5rem; font-weight: bold; font-family: monospace; }
	.bearing-info .distance { font-size: 1.25rem; color: var(--color-accent); font-family: monospace; }

	/* Search Patterns */
	.search-patterns { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.search-patterns button { display: flex; flex-direction: column; padding: 0.75rem; background: var(--color-bg-primary); border: 2px solid var(--color-border); border-radius: 0.25rem; cursor: pointer; text-align: left; }
	.search-patterns button.selected { border-color: var(--color-accent); }
	.pattern-name { font-weight: 500; color: var(--color-text-primary); }
	.pattern-desc { font-size: 0.75rem; color: var(--color-text-secondary); }
	.navigate-btn { width: 100%; padding: 1rem; background: var(--color-success); color: white; border: none; border-radius: 0.25rem; font-weight: bold; font-size: 1rem; cursor: pointer; }

	/* Drift */
	.drift-factors { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.factor { display: flex; justify-content: space-between; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.factor-label { color: var(--color-text-secondary); }
	.factor-value { font-family: monospace; }
	.drift-estimate { padding: 0.75rem; background: var(--color-warning); border-radius: 0.25rem; text-align: center; }
	.drift-estimate .label { display: block; font-size: 0.75rem; opacity: 0.8; }
	.drift-estimate .value { font-weight: bold; }

	/* Vessel */
	.vessel-info { display: flex; flex-direction: column; gap: 0.5rem; }
	.info-row { display: flex; justify-content: space-between; }
	.info-row .label { color: var(--color-text-secondary); }
	.info-row .value { font-family: monospace; }

	/* Actions */
	.action-buttons { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; }
	.action-btn { display: flex; flex-direction: column; align-items: center; padding: 1rem; border: none; border-radius: 0.25rem; cursor: pointer; }
	.action-btn .icon { font-size: 1.5rem; margin-bottom: 0.25rem; }
	.action-btn .text { font-size: 0.75rem; font-weight: 500; }
	.action-btn.rescued { background: var(--color-success); color: white; }
	.action-btn.alert { background: var(--color-warning); color: black; }
	.action-btn.cancel { background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); }

	/* Checklist */
	.checklist { display: flex; flex-direction: column; gap: 0.5rem; }
	.checklist label { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; cursor: pointer; font-size: 0.875rem; }
	.checklist input[type="checkbox"] { width: 18px; height: 18px; }

	@media (max-width: 1000px) {
		.mob-grid { grid-template-columns: 1fr 1fr; }
	}
	@media (max-width: 700px) {
		.mob-grid { grid-template-columns: 1fr; }
	}
</style>
