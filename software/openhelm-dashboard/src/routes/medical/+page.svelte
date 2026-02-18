<script lang="ts">
	import { onMount } from 'svelte';

	let search = '';
	let inventoryAlerts: any[] = [];
	let commonConditions = [
		{ id: 'seasickness', name: 'Seasickness', icon: '🤢' },
		{ id: 'cuts', name: 'Cuts & Wounds', icon: '🩹' },
		{ id: 'burns', name: 'Burns', icon: '🔥' },
		{ id: 'hypothermia', name: 'Hypothermia', icon: '🥶' },
		{ id: 'heatstroke', name: 'Heat Stroke', icon: '🥵' },
		{ id: 'fractures', name: 'Fractures', icon: '🦴' },
	];
	let emergencyProtocols = [
		{ id: 'cpr', name: 'CPR', icon: '❤️' },
		{ id: 'choking', name: 'Choking', icon: '😰' },
		{ id: 'bleeding', name: 'Severe Bleeding', icon: '🩸' },
		{ id: 'drowning', name: 'Drowning/MOB', icon: '🌊' },
	];

	onMount(async () => {
		const res = await fetch('/api/medical/inventory/alerts');
		if (res.ok) inventoryAlerts = await res.json();
	});

	async function doSearch() {
		if (!search.trim()) return;
		window.location.href = `/medical/search?q=${encodeURIComponent(search)}`;
	}
</script>

<svelte:head>
	<title>Medical Reference - OpenHelm</title>
</svelte:head>

<div class="medical-page">
	<header>
		<h1>🏥 Medical Reference</h1>
		<span class="offline-badge">📴 Works Offline</span>
	</header>

	{#if inventoryAlerts.length > 0}
		<div class="alerts">
			<span class="icon">⚠️</span>
			<span>{inventoryAlerts.length} medical supplies need attention</span>
			<a href="/medical/inventory">View</a>
		</div>
	{/if}

	<div class="search-box">
		<input
			type="text"
			placeholder="Search symptoms, conditions, treatments..."
			bind:value={search}
			on:keypress={(e) => e.key === 'Enter' && doSearch()}
		/>
		<button on:click={doSearch}>🔍</button>
	</div>

	<div class="emergency">
		<h2>🚨 Emergency Protocols</h2>
		<div class="protocol-grid">
			{#each emergencyProtocols as protocol}
				<a href="/medical/emergency/{protocol.id}" class="protocol">
					<span class="icon">{protocol.icon}</span>
					<span class="name">{protocol.name}</span>
				</a>
			{/each}
		</div>
	</div>

	<div class="conditions">
		<h2>📋 Common Conditions</h2>
		<div class="condition-grid">
			{#each commonConditions as condition}
				<a href="/medical/condition/{condition.id}" class="condition">
					<span class="icon">{condition.icon}</span>
					<span class="name">{condition.name}</span>
				</a>
			{/each}
		</div>
	</div>

	<div class="sections">
		<a href="/medical/inventory" class="section">
			<span class="icon">💊</span>
			<span class="title">Medical Inventory</span>
			<span class="desc">Track medications & supplies</span>
		</a>
		<a href="/medical/firstaid" class="section">
			<span class="icon">🩹</span>
			<span class="title">First Aid Guide</span>
			<span class="desc">Step-by-step procedures</span>
		</a>
		<a href="/medical/reference" class="section">
			<span class="icon">📖</span>
			<span class="title">Medical Reference</span>
			<span class="desc">WHO Ship's Medicine Chest</span>
		</a>
		<a href="/medical/contacts" class="section">
			<span class="icon">📞</span>
			<span class="title">Emergency Contacts</span>
			<span class="desc">MRCC, Medico, Coast Guard</span>
		</a>
	</div>
</div>

<style>
	.medical-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.offline-badge { padding: 0.5rem 1rem; background: #00cc66; color: white; border-radius: 0.5rem; font-size: 0.9rem; }
	.alerts { display: flex; align-items: center; gap: 0.5rem; padding: 1rem; background: #ff9900; color: black; border-radius: 0.5rem; margin-bottom: 1rem; }
	.alerts a { margin-left: auto; color: inherit; font-weight: bold; }
	.search-box { display: flex; gap: 0.5rem; margin-bottom: 1.5rem; }
	input { flex: 1; padding: 1rem; background: #333; border: none; border-radius: 0.5rem; color: white; font-size: 1rem; }
	.search-box button { padding: 1rem 1.5rem; background: #0066ff; border: none; border-radius: 0.5rem; cursor: pointer; font-size: 1rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1.1rem; }
	.emergency { background: #440000; padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	.emergency h2 { color: #ff6666; }
	.protocol-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 0.5rem; }
	.protocol { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: rgba(255,0,0,0.2); border-radius: 0.5rem; text-decoration: none; color: white; border: 1px solid #ff4444; }
	.protocol .icon { font-size: 2rem; }
	.protocol .name { font-weight: bold; margin-top: 0.25rem; }
	.conditions { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	.condition-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.5rem; }
	.condition { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.condition .icon { font-size: 2rem; }
	.condition .name { font-size: 0.9rem; margin-top: 0.25rem; text-align: center; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 1.5rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; text-align: center; }
	.section .icon { font-size: 2rem; margin-bottom: 0.5rem; }
	.section .title { font-weight: bold; }
	.section .desc { font-size: 0.8rem; opacity: 0.7; margin-top: 0.25rem; }
</style>
