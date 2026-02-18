<script>
	import { onMount } from 'svelte';
	import Gauge from '$lib/components/Gauge.svelte';

	let mode = 'standby'; // standby, compass, gps, wind
	let engaged = false;
	let commandHeading = 245;
	let currentHeading = 245;
	let rudderAngle = 0;
	let crossTrackError = 0;

	// PyPilot connection status
	let pypilotConnected = true;
	let lastUpdate = new Date();

	const modes = [
		{ id: 'standby', label: 'Standby', icon: 'pause' },
		{ id: 'compass', label: 'Compass', icon: 'compass' },
		{ id: 'gps', label: 'GPS/Nav', icon: 'navigation' },
		{ id: 'wind', label: 'Wind', icon: 'wind' }
	];

	// Simulate heading updates
	onMount(() => {
		const interval = setInterval(() => {
			if (engaged && mode !== 'standby') {
				// Simulate autopilot steering towards command heading
				const diff = commandHeading - currentHeading;
				const normalizedDiff = ((diff + 180) % 360) - 180;
				currentHeading = (currentHeading + normalizedDiff * 0.1 + 360) % 360;
				rudderAngle = Math.max(-30, Math.min(30, normalizedDiff * 0.3));
			} else {
				// Random drift when not engaged
				currentHeading = (currentHeading + (Math.random() - 0.5) * 0.5 + 360) % 360;
				rudderAngle = (Math.random() - 0.5) * 5;
			}
			lastUpdate = new Date();
		}, 500);

		return () => clearInterval(interval);
	});

	function setMode(newMode) {
		if (newMode === 'standby') {
			engaged = false;
		}
		mode = newMode;
	}

	function toggleEngage() {
		if (mode === 'standby') {
			mode = 'compass';
		}
		engaged = !engaged;
		if (engaged) {
			commandHeading = Math.round(currentHeading);
		}
	}

	function adjustHeading(delta) {
		commandHeading = (commandHeading + delta + 360) % 360;
	}

	function tack(direction) {
		// Simulate a tack maneuver
		const tackAngle = direction === 'port' ? -100 : 100;
		commandHeading = (commandHeading + tackAngle + 360) % 360;
	}
</script>

<svelte:head>
	<title>Autopilot - OpenHelm</title>
</svelte:head>

<div class="autopilot-page">
	<div class="autopilot-header">
		<h1>Autopilot Control</h1>
		<div class="connection-status" class:connected={pypilotConnected}>
			<span class="status-indicator" class:status-online={pypilotConnected} class:status-offline={!pypilotConnected}></span>
			<span>PyPilot {pypilotConnected ? 'Connected' : 'Disconnected'}</span>
		</div>
	</div>

	<!-- Main Compass Display -->
	<section class="card compass-section">
		<div class="compass-display">
			<div class="compass-ring">
				<svg viewBox="0 0 200 200" class="compass-svg">
					<!-- Compass Rose -->
					<circle cx="100" cy="100" r="95" fill="none" stroke="var(--color-border)" stroke-width="2"/>
					<circle cx="100" cy="100" r="75" fill="none" stroke="var(--color-border)" stroke-width="1"/>

					<!-- Cardinal marks -->
					{#each [0, 90, 180, 270] as angle}
						<line
							x1="100"
							y1="10"
							x2="100"
							y2="25"
							stroke="var(--color-text-primary)"
							stroke-width="2"
							transform="rotate({angle} 100 100)"
						/>
					{/each}

					<!-- Degree marks -->
					{#each Array(36).fill(0).map((_, i) => i * 10) as angle}
						<line
							x1="100"
							y1="10"
							x2="100"
							y2="{angle % 30 === 0 ? 20 : 15}"
							stroke="var(--color-text-muted)"
							stroke-width="1"
							transform="rotate({angle} 100 100)"
						/>
					{/each}

					<!-- Command heading marker (when engaged) -->
					{#if engaged}
						<line
							x1="100"
							y1="30"
							x2="100"
							y2="50"
							stroke="var(--color-success)"
							stroke-width="3"
							transform="rotate({commandHeading} 100 100)"
						/>
					{/if}

					<!-- Current heading indicator -->
					<polygon
						points="100,25 95,45 100,40 105,45"
						fill="var(--color-accent)"
						transform="rotate({currentHeading} 100 100)"
					/>

					<!-- Center display -->
					<text x="100" y="95" text-anchor="middle" class="heading-value" fill="var(--color-text-primary)">
						{Math.round(currentHeading)}°
					</text>
					<text x="100" y="115" text-anchor="middle" class="heading-label" fill="var(--color-text-muted)">
						HDG
					</text>
				</svg>
			</div>
		</div>

		{#if engaged}
			<div class="command-display">
				<span class="command-label">Command</span>
				<span class="command-value">{commandHeading}°</span>
			</div>
		{/if}
	</section>

	<!-- Mode Selection -->
	<section class="card mode-section">
		<h2 class="card-title">Mode</h2>
		<div class="mode-buttons">
			{#each modes as modeOption}
				<button
					class="mode-btn"
					class:active={mode === modeOption.id}
					class:engaged={engaged && mode === modeOption.id}
					on:click={() => setMode(modeOption.id)}
				>
					{modeOption.label}
				</button>
			{/each}
		</div>
	</section>

	<!-- Engage/Disengage -->
	<section class="card engage-section">
		<button
			class="engage-btn"
			class:engaged={engaged}
			on:click={toggleEngage}
		>
			{engaged ? 'DISENGAGE' : 'ENGAGE'}
		</button>
	</section>

	<!-- Heading Adjustment -->
	<section class="card heading-section">
		<h2 class="card-title">Heading Adjustment</h2>
		<div class="heading-controls">
			<button class="adjust-btn large" on:click={() => adjustHeading(-10)} disabled={!engaged}>
				-10°
			</button>
			<button class="adjust-btn" on:click={() => adjustHeading(-1)} disabled={!engaged}>
				-1°
			</button>
			<div class="current-cmd">
				{engaged ? commandHeading + '°' : '--'}
			</div>
			<button class="adjust-btn" on:click={() => adjustHeading(1)} disabled={!engaged}>
				+1°
			</button>
			<button class="adjust-btn large" on:click={() => adjustHeading(10)} disabled={!engaged}>
				+10°
			</button>
		</div>
	</section>

	<!-- Tack Buttons -->
	<section class="card tack-section">
		<h2 class="card-title">Tack</h2>
		<div class="tack-buttons">
			<button class="tack-btn port" on:click={() => tack('port')} disabled={!engaged}>
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<polyline points="15 18 9 12 15 6"></polyline>
				</svg>
				Port
			</button>
			<button class="tack-btn starboard" on:click={() => tack('starboard')} disabled={!engaged}>
				Starboard
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<polyline points="9 18 15 12 9 6"></polyline>
				</svg>
			</button>
		</div>
	</section>

	<!-- Rudder Indicator -->
	<section class="card rudder-section">
		<h2 class="card-title">Rudder</h2>
		<div class="rudder-indicator">
			<div class="rudder-scale">
				<span>30° P</span>
				<span>0°</span>
				<span>30° S</span>
			</div>
			<div class="rudder-bar">
				<div
					class="rudder-position"
					style="left: {50 + (rudderAngle / 30) * 50}%"
				></div>
			</div>
		</div>
	</section>
</div>

<style>
	.autopilot-page {
		display: flex;
		flex-direction: column;
		gap: 1rem;
		max-width: 600px;
		margin: 0 auto;
	}

	.autopilot-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.autopilot-header h1 {
		font-size: 1.25rem;
		font-weight: 600;
	}

	.connection-status {
		display: flex;
		align-items: center;
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.connection-status.connected {
		color: var(--color-success);
	}

	.compass-section {
		padding: 1.5rem;
	}

	.compass-display {
		display: flex;
		justify-content: center;
	}

	.compass-ring {
		width: 200px;
		height: 200px;
	}

	.compass-svg {
		width: 100%;
		height: 100%;
	}

	.compass-svg .heading-value {
		font-family: var(--font-mono);
		font-size: 28px;
		font-weight: 700;
	}

	.compass-svg .heading-label {
		font-size: 12px;
		text-transform: uppercase;
	}

	.command-display {
		display: flex;
		justify-content: center;
		align-items: center;
		gap: 0.5rem;
		margin-top: 1rem;
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.command-label {
		font-size: 0.75rem;
		color: var(--color-text-muted);
		text-transform: uppercase;
	}

	.command-value {
		font-family: var(--font-mono);
		font-size: 1.25rem;
		font-weight: 600;
		color: var(--color-success);
	}

	.mode-section {
		padding: 1rem;
	}

	.mode-buttons {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 0.5rem;
		margin-top: 0.5rem;
	}

	.mode-btn {
		padding: 0.75rem 0.5rem;
		font-size: 0.75rem;
		font-weight: 500;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
		transition: all 0.15s ease;
	}

	.mode-btn:hover {
		background-color: var(--color-bg-hover);
	}

	.mode-btn.active {
		background-color: var(--color-accent);
		border-color: var(--color-accent);
		color: white;
	}

	.mode-btn.engaged {
		background-color: var(--color-success);
		border-color: var(--color-success);
	}

	.engage-section {
		padding: 1rem;
	}

	.engage-btn {
		width: 100%;
		padding: 1.25rem;
		font-size: 1.25rem;
		font-weight: 700;
		background-color: var(--color-success);
		border: none;
		color: white;
		border-radius: var(--radius-md);
		transition: all 0.15s ease;
	}

	.engage-btn:hover {
		filter: brightness(1.1);
	}

	.engage-btn.engaged {
		background-color: var(--color-danger);
	}

	.heading-section {
		padding: 1rem;
	}

	.heading-controls {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		margin-top: 0.5rem;
	}

	.adjust-btn {
		padding: 0.75rem 1rem;
		font-size: 0.875rem;
		font-weight: 500;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		color: var(--color-text-primary);
		border-radius: var(--radius-sm);
	}

	.adjust-btn.large {
		padding: 0.75rem 1.25rem;
		font-weight: 600;
	}

	.adjust-btn:hover:not(:disabled) {
		background-color: var(--color-bg-hover);
	}

	.adjust-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.current-cmd {
		font-family: var(--font-mono);
		font-size: 1.5rem;
		font-weight: 700;
		padding: 0 1rem;
		min-width: 80px;
		text-align: center;
	}

	.tack-section {
		padding: 1rem;
	}

	.tack-buttons {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.75rem;
		margin-top: 0.5rem;
	}

	.tack-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		padding: 1rem;
		font-size: 0.875rem;
		font-weight: 600;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		color: var(--color-text-primary);
		border-radius: var(--radius-sm);
	}

	.tack-btn:hover:not(:disabled) {
		background-color: var(--color-bg-hover);
	}

	.tack-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.tack-btn.port {
		border-color: #ef4444;
	}

	.tack-btn.starboard {
		border-color: #22c55e;
	}

	.rudder-section {
		padding: 1rem;
	}

	.rudder-indicator {
		margin-top: 0.5rem;
	}

	.rudder-scale {
		display: flex;
		justify-content: space-between;
		font-size: 0.75rem;
		color: var(--color-text-muted);
		margin-bottom: 0.25rem;
	}

	.rudder-bar {
		position: relative;
		height: 12px;
		background-color: var(--color-bg-secondary);
		border-radius: 6px;
		overflow: hidden;
	}

	.rudder-position {
		position: absolute;
		top: 2px;
		width: 8px;
		height: 8px;
		background-color: var(--color-accent);
		border-radius: 50%;
		transform: translateX(-50%);
		transition: left 0.1s ease;
	}
</style>
