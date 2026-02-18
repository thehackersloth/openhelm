<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	let powerData = {
		batteries: [
			{ id: 'house', name: 'House Bank', voltage: 12.8, capacity: 85, current: -5.2 },
			{ id: 'start', name: 'Start Battery', voltage: 12.9, capacity: 100, current: 0 }
		],
		solar: { watts: 120, daily: 850 },
		alternator: { active: false, watts: 0 },
		loads: { total: 42, items: [] },
		tanks: {
			water: [{ name: 'Port', level: 75 }, { name: 'Starboard', level: 80 }],
			fuel: [{ name: 'Main', level: 60 }],
			holding: [{ name: 'Holding', level: 30 }]
		}
	};

	let ws: WebSocket;

	onMount(() => {
		ws = new WebSocket(`ws://${window.location.host}/api/power`);
		ws.onmessage = (e) => {
			powerData = { ...powerData, ...JSON.parse(e.data) };
		};
	});

	onDestroy(() => ws?.close());

	function getBatteryColor(capacity: number): string {
		if (capacity > 60) return '#00cc66';
		if (capacity > 30) return '#ffaa00';
		return '#ff4444';
	}
</script>

<svelte:head>
	<title>Power & Tanks - OpenHelm</title>
</svelte:head>

<div class="power-page">
	<header>
		<h1>⚡ Power & Tanks</h1>
	</header>

	<div class="grid">
		<div class="card batteries">
			<h2>🔋 Batteries</h2>
			{#each powerData.batteries as battery}
				<div class="battery">
					<div class="battery-header">
						<span class="name">{battery.name}</span>
						<span class="voltage">{battery.voltage.toFixed(1)}V</span>
					</div>
					<div class="battery-bar">
						<div class="fill" style="width: {battery.capacity}%; background: {getBatteryColor(battery.capacity)}"></div>
					</div>
					<div class="battery-stats">
						<span>{battery.capacity}%</span>
						<span>{battery.current > 0 ? '+' : ''}{battery.current.toFixed(1)}A</span>
					</div>
				</div>
			{/each}
		</div>

		<div class="card solar">
			<h2>☀️ Solar</h2>
			<div class="solar-stats">
				<div class="stat">
					<span class="value">{powerData.solar.watts}</span>
					<span class="label">Watts Now</span>
				</div>
				<div class="stat">
					<span class="value">{powerData.solar.daily}</span>
					<span class="label">Wh Today</span>
				</div>
			</div>
		</div>

		<div class="card loads">
			<h2>⚡ Power Budget</h2>
			<div class="load-summary">
				<span>Total Load: {powerData.loads.total}W</span>
				<span>Time Remaining: ~18h</span>
			</div>
		</div>

		<div class="card tanks">
			<h2>💧 Water Tanks</h2>
			{#each powerData.tanks.water as tank}
				<div class="tank">
					<span class="name">{tank.name}</span>
					<div class="tank-bar">
						<div class="fill water" style="width: {tank.level}%"></div>
					</div>
					<span class="level">{tank.level}%</span>
				</div>
			{/each}
		</div>

		<div class="card tanks">
			<h2>⛽ Fuel Tanks</h2>
			{#each powerData.tanks.fuel as tank}
				<div class="tank">
					<span class="name">{tank.name}</span>
					<div class="tank-bar">
						<div class="fill fuel" style="width: {tank.level}%"></div>
					</div>
					<span class="level">{tank.level}%</span>
				</div>
			{/each}
		</div>

		<div class="card tanks">
			<h2>🚽 Holding Tank</h2>
			{#each powerData.tanks.holding as tank}
				<div class="tank">
					<span class="name">{tank.name}</span>
					<div class="tank-bar">
						<div class="fill holding" style="width: {tank.level}%"></div>
					</div>
					<span class="level">{tank.level}%</span>
				</div>
			{/each}
		</div>
	</div>
</div>

<style>
	.power-page { padding: 1rem; }
	header { margin-bottom: 1rem; }
	h1 { margin: 0; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.battery { margin-bottom: 1rem; }
	.battery:last-child { margin-bottom: 0; }
	.battery-header { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
	.battery-bar { height: 24px; background: #333; border-radius: 0.25rem; overflow: hidden; }
	.battery-bar .fill { height: 100%; transition: width 0.5s; }
	.battery-stats { display: flex; justify-content: space-between; margin-top: 0.25rem; font-size: 0.9rem; opacity: 0.8; }
	.solar-stats { display: flex; gap: 2rem; }
	.stat { display: flex; flex-direction: column; align-items: center; }
	.stat .value { font-size: 2rem; font-weight: bold; }
	.stat .label { font-size: 0.8rem; opacity: 0.7; }
	.load-summary { display: flex; flex-direction: column; gap: 0.5rem; }
	.tank { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem; }
	.tank .name { width: 80px; }
	.tank-bar { flex: 1; height: 20px; background: #333; border-radius: 0.25rem; overflow: hidden; }
	.tank-bar .fill { height: 100%; }
	.fill.water { background: #0088ff; }
	.fill.fuel { background: #ffaa00; }
	.fill.holding { background: #885500; }
	.tank .level { width: 40px; text-align: right; }
</style>
