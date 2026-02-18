<script lang="ts">
	let shipStats = {
		hoursUnderway: 1250,
		nauticalMiles: 8500,
		maintenanceDue: 3,
		inventoryAlerts: 5,
	};
</script>

<svelte:head>
	<title>Ship - OpenHelm</title>
</svelte:head>

<div class="ship-page">
	<header>
		<h1>🚢 Ship Management</h1>
	</header>

	<div class="stats">
		<div class="stat">
			<span class="value">{shipStats.hoursUnderway}</span>
			<span class="label">Hours Underway</span>
		</div>
		<div class="stat">
			<span class="value">{shipStats.nauticalMiles}</span>
			<span class="label">Nautical Miles</span>
		</div>
		<div class="stat warning">
			<span class="value">{shipStats.maintenanceDue}</span>
			<span class="label">Maintenance Due</span>
		</div>
		<div class="stat warning">
			<span class="value">{shipStats.inventoryAlerts}</span>
			<span class="label">Inventory Alerts</span>
		</div>
	</div>

	<div class="sections">
		<a href="/ship/log" class="section">
			<span class="icon">📔</span>
			<span class="title">Ship's Log</span>
			<span class="desc">Record positions, weather, events</span>
		</a>
		<a href="/ship/maintenance" class="section">
			<span class="icon">🔧</span>
			<span class="title">Maintenance</span>
			<span class="desc">Track scheduled maintenance tasks</span>
		</a>
		<a href="/ship/inventory" class="section">
			<span class="icon">📦</span>
			<span class="title">Inventory</span>
			<span class="desc">Provisions, spares, safety gear</span>
		</a>
		<a href="/ship/power" class="section">
			<span class="icon">⚡</span>
			<span class="title">Power & Tanks</span>
			<span class="desc">Batteries, solar, water, fuel</span>
		</a>
	</div>
</div>

<style>
	.ship-page { padding: 1rem; }
	header { margin-bottom: 1rem; }
	h1 { margin: 0; }
	.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }
	.stat { padding: 1.5rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-align: center; }
	.stat .value { display: block; font-size: 2rem; font-weight: bold; }
	.stat .label { font-size: 0.8rem; opacity: 0.7; }
	.stat.warning .value { color: #ff9900; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 2rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; text-align: center; transition: transform 0.2s; }
	.section:hover { transform: translateY(-2px); }
	.section .icon { font-size: 3rem; margin-bottom: 0.5rem; }
	.section .title { font-size: 1.2rem; font-weight: bold; }
	.section .desc { font-size: 0.9rem; opacity: 0.7; margin-top: 0.5rem; }
</style>
