<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface Battery {
		id: string;
		name: string;
		voltage: number;
		capacity: number;
		current: number;
		temperature: number;
		state: 'charging' | 'discharging' | 'idle';
	}

	interface SolarPanel {
		id: string;
		name: string;
		watts: number;
		voltage: number;
		current: number;
	}

	interface Load {
		id: string;
		name: string;
		watts: number;
		enabled: boolean;
		priority: 'critical' | 'normal' | 'low';
	}

	interface Tank {
		id: string;
		name: string;
		type: 'water' | 'fuel' | 'holding' | 'lpg';
		level: number;
		capacity: number;
		unit: string;
	}

	let batteries: Battery[] = [
		{ id: 'house', name: 'House Bank', voltage: 12.8, capacity: 85, current: -5.2, temperature: 24, state: 'discharging' },
		{ id: 'start', name: 'Start Battery', voltage: 12.9, capacity: 100, current: 0, temperature: 22, state: 'idle' }
	];

	let solar: SolarPanel[] = [
		{ id: 'panel1', name: 'Port Panel', watts: 85, voltage: 18.2, current: 4.7 },
		{ id: 'panel2', name: 'Stbd Panel', watts: 78, voltage: 17.9, current: 4.4 }
	];

	let loads: Load[] = [
		{ id: 'nav', name: 'Navigation', watts: 25, enabled: true, priority: 'critical' },
		{ id: 'autopilot', name: 'Autopilot', watts: 35, enabled: true, priority: 'critical' },
		{ id: 'radar', name: 'Radar', watts: 28, enabled: false, priority: 'normal' },
		{ id: 'fridge', name: 'Refrigerator', watts: 45, enabled: true, priority: 'normal' },
		{ id: 'lights', name: 'Cabin Lights', watts: 12, enabled: true, priority: 'low' },
		{ id: 'watermaker', name: 'Watermaker', watts: 180, enabled: false, priority: 'low' }
	];

	let tanks: Tank[] = [
		{ id: 'water_port', name: 'Water Port', type: 'water', level: 75, capacity: 200, unit: 'L' },
		{ id: 'water_stbd', name: 'Water Stbd', type: 'water', level: 82, capacity: 200, unit: 'L' },
		{ id: 'fuel_main', name: 'Fuel Main', type: 'fuel', level: 58, capacity: 400, unit: 'L' },
		{ id: 'fuel_day', name: 'Fuel Day', type: 'fuel', level: 90, capacity: 50, unit: 'L' },
		{ id: 'holding', name: 'Holding', type: 'holding', level: 35, capacity: 100, unit: 'L' },
		{ id: 'lpg', name: 'LPG', type: 'lpg', level: 60, capacity: 10, unit: 'kg' }
	];

	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => {
		ws?.close();
	});

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/power`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.batteries) batteries = data.batteries;
				if (data.solar) solar = data.solar;
				if (data.loads) loads = data.loads;
				if (data.tanks) tanks = data.tanks;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function toggleLoad(id: string) {
		loads = loads.map(l => l.id === id ? { ...l, enabled: !l.enabled } : l);
		ws?.send(JSON.stringify({ action: 'toggleLoad', id }));
	}

	function getBatteryColor(capacity: number): string {
		if (capacity > 60) return 'var(--color-success)';
		if (capacity > 30) return 'var(--color-warning)';
		return 'var(--color-danger)';
	}

	function getTankColor(type: string): string {
		switch (type) {
			case 'water': return '#0088ff';
			case 'fuel': return '#ffaa00';
			case 'holding': return '#885500';
			case 'lpg': return '#ff6600';
			default: return '#888888';
		}
	}

	$: totalSolarWatts = solar.reduce((sum, p) => sum + p.watts, 0);
	$: totalLoadWatts = loads.filter(l => l.enabled).reduce((sum, l) => sum + l.watts, 0);
	$: netPower = totalSolarWatts - totalLoadWatts;
	$: totalWaterLiters = tanks.filter(t => t.type === 'water').reduce((sum, t) => sum + (t.level / 100) * t.capacity, 0);
	$: totalFuelLiters = tanks.filter(t => t.type === 'fuel').reduce((sum, t) => sum + (t.level / 100) * t.capacity, 0);
	$: hoursRemaining = batteries[0] ? Math.round((batteries[0].capacity / 100) * 400 / totalLoadWatts) : 0;
</script>

<svelte:head>
	<title>Power & Tanks - OpenHelm</title>
</svelte:head>

<div class="power-page">
	<header>
		<h1>Power & Tanks</h1>
		<div class="power-summary">
			<span class="summary-item" class:positive={netPower >= 0} class:negative={netPower < 0}>
				{netPower >= 0 ? '+' : ''}{netPower}W net
			</span>
			<span class="summary-item">~{hoursRemaining}h remaining</span>
		</div>
	</header>

	<div class="dashboard-grid">
		<!-- Batteries Section -->
		<section class="card batteries-card">
			<h2>Batteries</h2>
			<div class="batteries-grid">
				{#each batteries as battery}
					<div class="battery-card">
						<div class="battery-header">
							<span class="battery-name">{battery.name}</span>
							<span class="battery-state" class:charging={battery.state === 'charging'} class:discharging={battery.state === 'discharging'}>
								{battery.state}
							</span>
						</div>
						<div class="battery-voltage">{battery.voltage.toFixed(2)}V</div>
						<div class="battery-bar-container">
							<div class="battery-bar" style="width: {battery.capacity}%; background: {getBatteryColor(battery.capacity)}"></div>
						</div>
						<div class="battery-stats">
							<span>{battery.capacity}%</span>
							<span>{battery.current > 0 ? '+' : ''}{battery.current.toFixed(1)}A</span>
							<span>{battery.temperature}°C</span>
						</div>
					</div>
				{/each}
			</div>
		</section>

		<!-- Solar Section -->
		<section class="card solar-card">
			<h2>Solar</h2>
			<div class="solar-total">
				<span class="solar-watts">{totalSolarWatts}</span>
				<span class="solar-unit">W</span>
			</div>
			<div class="solar-panels">
				{#each solar as panel}
					<div class="panel-row">
						<span class="panel-name">{panel.name}</span>
						<span class="panel-watts">{panel.watts}W</span>
						<span class="panel-detail">{panel.voltage.toFixed(1)}V / {panel.current.toFixed(1)}A</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Loads Section -->
		<section class="card loads-card">
			<h2>Active Loads ({totalLoadWatts}W)</h2>
			<div class="loads-list">
				{#each loads as load}
					<div class="load-row" class:disabled={!load.enabled}>
						<button class="load-toggle" on:click={() => toggleLoad(load.id)} class:active={load.enabled}>
							{load.enabled ? 'ON' : 'OFF'}
						</button>
						<span class="load-name">{load.name}</span>
						<span class="load-priority priority-{load.priority}">{load.priority}</span>
						<span class="load-watts">{load.watts}W</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Water Tanks -->
		<section class="card tanks-card">
			<h2>Water ({Math.round(totalWaterLiters)}L total)</h2>
			{#each tanks.filter(t => t.type === 'water') as tank}
				<div class="tank-row">
					<span class="tank-name">{tank.name}</span>
					<div class="tank-bar-container">
						<div class="tank-bar" style="width: {tank.level}%; background: {getTankColor(tank.type)}"></div>
					</div>
					<span class="tank-level">{tank.level}%</span>
					<span class="tank-volume">{Math.round((tank.level / 100) * tank.capacity)}{tank.unit}</span>
				</div>
			{/each}
		</section>

		<!-- Fuel Tanks -->
		<section class="card tanks-card">
			<h2>Fuel ({Math.round(totalFuelLiters)}L total)</h2>
			{#each tanks.filter(t => t.type === 'fuel') as tank}
				<div class="tank-row">
					<span class="tank-name">{tank.name}</span>
					<div class="tank-bar-container">
						<div class="tank-bar" style="width: {tank.level}%; background: {getTankColor(tank.type)}"></div>
					</div>
					<span class="tank-level">{tank.level}%</span>
					<span class="tank-volume">{Math.round((tank.level / 100) * tank.capacity)}{tank.unit}</span>
				</div>
			{/each}
		</section>

		<!-- Other Tanks -->
		<section class="card tanks-card">
			<h2>Other Tanks</h2>
			{#each tanks.filter(t => t.type !== 'water' && t.type !== 'fuel') as tank}
				<div class="tank-row">
					<span class="tank-name">{tank.name}</span>
					<div class="tank-bar-container">
						<div class="tank-bar" style="width: {tank.level}%; background: {getTankColor(tank.type)}"></div>
					</div>
					<span class="tank-level">{tank.level}%</span>
					<span class="tank-volume">{Math.round((tank.level / 100) * tank.capacity)}{tank.unit}</span>
				</div>
			{/each}
		</section>
	</div>
</div>

<style>
	.power-page {
		padding: 1rem;
		max-width: 1400px;
		margin: 0 auto;
	}

	header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1.5rem;
	}

	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.power-summary {
		display: flex;
		gap: 1rem;
	}

	.summary-item {
		padding: 0.25rem 0.75rem;
		background: var(--color-bg-secondary);
		border-radius: 1rem;
		font-size: 0.875rem;
	}

	.summary-item.positive { color: var(--color-success); }
	.summary-item.negative { color: var(--color-danger); }

	.dashboard-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
		gap: 1rem;
	}

	.card {
		background: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		border-radius: 0.5rem;
		padding: 1rem;
	}

	/* Batteries */
	.batteries-grid { display: flex; flex-direction: column; gap: 1rem; }
	.battery-card { background: var(--color-bg-primary); padding: 0.75rem; border-radius: 0.375rem; }
	.battery-header { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
	.battery-name { font-weight: 500; }
	.battery-state { font-size: 0.75rem; text-transform: uppercase; opacity: 0.7; }
	.battery-state.charging { color: var(--color-success); }
	.battery-state.discharging { color: var(--color-warning); }
	.battery-voltage { font-size: 1.5rem; font-weight: bold; font-family: monospace; }
	.battery-bar-container { height: 8px; background: var(--color-bg-tertiary); border-radius: 4px; margin: 0.5rem 0; overflow: hidden; }
	.battery-bar { height: 100%; transition: width 0.5s; }
	.battery-stats { display: flex; justify-content: space-between; font-size: 0.875rem; color: var(--color-text-secondary); }

	/* Solar */
	.solar-total { text-align: center; margin-bottom: 1rem; }
	.solar-watts { font-size: 3rem; font-weight: bold; color: var(--color-success); }
	.solar-unit { font-size: 1.5rem; color: var(--color-text-secondary); }
	.solar-panels { display: flex; flex-direction: column; gap: 0.5rem; }
	.panel-row { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.panel-name { flex: 1; }
	.panel-watts { font-weight: 500; color: var(--color-success); }
	.panel-detail { font-size: 0.75rem; color: var(--color-text-secondary); }

	/* Loads */
	.loads-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.load-row { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.load-row.disabled { opacity: 0.5; }
	.load-toggle { padding: 0.25rem 0.5rem; border: none; border-radius: 0.25rem; font-size: 0.75rem; cursor: pointer; background: var(--color-bg-tertiary); color: var(--color-text-secondary); }
	.load-toggle.active { background: var(--color-success); color: white; }
	.load-name { flex: 1; }
	.load-priority { font-size: 0.625rem; text-transform: uppercase; padding: 0.125rem 0.375rem; border-radius: 0.25rem; }
	.priority-critical { background: #ff444433; color: #ff6666; }
	.priority-normal { background: #ffaa0033; color: #ffcc00; }
	.priority-low { background: #44ff4433; color: #66ff66; }
	.load-watts { font-family: monospace; color: var(--color-text-secondary); }

	/* Tanks */
	.tank-row { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem; }
	.tank-name { width: 100px; font-size: 0.875rem; }
	.tank-bar-container { flex: 1; height: 20px; background: var(--color-bg-tertiary); border-radius: 4px; overflow: hidden; }
	.tank-bar { height: 100%; transition: width 0.5s; }
	.tank-level { width: 40px; text-align: right; font-family: monospace; }
	.tank-volume { width: 60px; text-align: right; font-size: 0.75rem; color: var(--color-text-secondary); }
</style>
