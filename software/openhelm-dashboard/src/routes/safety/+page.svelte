<script lang="ts">
	import { onMount } from 'svelte';

	let safetyStatus = {
		mobDetection: true,
		aisActive: true,
		epirb: 'armed',
		lifejackets: 6,
		liferaft: 'checked',
		lastDrill: '2024-01-15',
		alerts: []
	};

	let crewLocations: any[] = [];

	onMount(async () => {
		const res = await fetch('/api/safety/status');
		if (res.ok) {
			safetyStatus = await res.json();
		}
	});

	function triggerMobAlarm() {
		if (confirm('Trigger MOB alarm? This will activate all emergency systems.')) {
			fetch('/api/safety/mob/activate', { method: 'POST' });
		}
	}

	function testAlarms() {
		fetch('/api/safety/test', { method: 'POST' });
	}
</script>

<svelte:head>
	<title>Safety - OpenHelm</title>
</svelte:head>

<div class="safety-page">
	<header>
		<h1>🛟 Safety Systems</h1>
		<button class="mob-btn" on:click={triggerMobAlarm}>
			🆘 MOB
		</button>
	</header>

	{#if safetyStatus.alerts.length > 0}
		<div class="alerts">
			{#each safetyStatus.alerts as alert}
				<div class="alert {alert.level}">{alert.message}</div>
			{/each}
		</div>
	{/if}

	<div class="grid">
		<div class="card status">
			<h2>System Status</h2>
			<div class="status-list">
				<div class="status-item" class:active={safetyStatus.mobDetection}>
					<span class="indicator"></span>
					<span>MOB Detection</span>
					<span>{safetyStatus.mobDetection ? 'Active' : 'Off'}</span>
				</div>
				<div class="status-item" class:active={safetyStatus.aisActive}>
					<span class="indicator"></span>
					<span>AIS Transponder</span>
					<span>{safetyStatus.aisActive ? 'Active' : 'Off'}</span>
				</div>
				<div class="status-item" class:active={safetyStatus.epirb === 'armed'}>
					<span class="indicator"></span>
					<span>EPIRB</span>
					<span>{safetyStatus.epirb}</span>
				</div>
			</div>
		</div>

		<div class="card equipment">
			<h2>Safety Equipment</h2>
			<ul>
				<li>
					<span>Lifejackets</span>
					<span>{safetyStatus.lifejackets} available</span>
				</li>
				<li>
					<span>Life Raft</span>
					<span>{safetyStatus.liferaft}</span>
				</li>
				<li>
					<span>Last Safety Drill</span>
					<span>{safetyStatus.lastDrill}</span>
				</li>
			</ul>
		</div>

		<div class="card crew">
			<h2>Crew Tracking</h2>
			<div class="crew-list">
				<div class="crew-member onboard">
					<span class="avatar">👤</span>
					<span class="name">Skipper</span>
					<span class="status">On Board</span>
				</div>
				<div class="crew-member onboard">
					<span class="avatar">👤</span>
					<span class="name">First Mate</span>
					<span class="status">On Board</span>
				</div>
			</div>
		</div>

		<div class="card procedures">
			<h2>Emergency Procedures</h2>
			<div class="procedure-list">
				<a href="/safety/mob" class="procedure">
					<span class="icon">🆘</span>
					<span>Man Overboard</span>
				</a>
				<a href="#fire" class="procedure">
					<span class="icon">🔥</span>
					<span>Fire</span>
				</a>
				<a href="#flooding" class="procedure">
					<span class="icon">💧</span>
					<span>Flooding</span>
				</a>
				<a href="#abandon" class="procedure">
					<span class="icon">🚨</span>
					<span>Abandon Ship</span>
				</a>
			</div>
		</div>
	</div>

	<div class="actions">
		<button on:click={testAlarms}>🔔 Test Alarms</button>
		<a href="/safety/checklist" class="btn">📋 Safety Checklist</a>
	</div>
</div>

<style>
	.safety-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.mob-btn { padding: 1rem 2rem; background: #ff0000; color: white; border: none; border-radius: 0.5rem; font-size: 1.2rem; font-weight: bold; cursor: pointer; animation: pulse 2s infinite; }
	.alerts { margin-bottom: 1rem; }
	.alert { padding: 1rem; border-radius: 0.5rem; margin-bottom: 0.5rem; }
	.alert.critical { background: #ff0000; color: white; }
	.alert.warning { background: #ff9900; color: black; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; margin-bottom: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.status-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.status-item { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; }
	.indicator { width: 10px; height: 10px; border-radius: 50%; background: #666; }
	.status-item.active .indicator { background: #00ff00; }
	ul { list-style: none; padding: 0; margin: 0; }
	li { display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid rgba(255,255,255,0.1); }
	.crew-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.crew-member { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; }
	.crew-member.onboard { border-left: 3px solid #00ff00; }
	.avatar { font-size: 1.5rem; }
	.name { flex: 1; }
	.procedure-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.5rem; }
	.procedure { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.procedure .icon { font-size: 2rem; }
	.actions { display: flex; gap: 1rem; }
	button, .btn { padding: 1rem 2rem; background: #333; color: white; border: none; border-radius: 0.5rem; cursor: pointer; text-decoration: none; }
	@keyframes pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(255,0,0,0.4); } 50% { box-shadow: 0 0 0 10px rgba(255,0,0,0); } }
</style>
