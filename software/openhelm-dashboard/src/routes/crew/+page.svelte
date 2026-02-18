<script lang="ts">
	import { onMount } from 'svelte';

	let crew: any[] = [];
	let currentWatch: any = null;
	let schedule: any[] = [];

	onMount(async () => {
		const res = await fetch('/api/crew');
		if (res.ok) {
			const data = await res.json();
			crew = data.crew || [];
			currentWatch = data.currentWatch;
			schedule = data.schedule || [];
		}
	});
</script>

<svelte:head>
	<title>Crew - OpenHelm</title>
</svelte:head>

<div class="crew-page">
	<header>
		<h1>👥 Crew Management</h1>
		<button class="btn">+ Add Crew</button>
	</header>

	<div class="grid">
		<div class="card current-watch">
			<h2>Current Watch</h2>
			{#if currentWatch}
				<div class="watch-info">
					<span class="time">{currentWatch.start} - {currentWatch.end}</span>
					<div class="crew-on-watch">
						{#each currentWatch.crew as person}
							<span class="person">{person}</span>
						{/each}
					</div>
				</div>
			{:else}
				<p class="empty">No watch scheduled</p>
			{/if}
		</div>

		<div class="card crew-list">
			<h2>Crew</h2>
			{#each crew as member}
				<div class="crew-member">
					<span class="avatar">{member.avatar || '👤'}</span>
					<div class="info">
						<span class="name">{member.name}</span>
						<span class="role">{member.role}</span>
					</div>
					<span class="status" class:on-watch={member.onWatch}>
						{member.onWatch ? 'On Watch' : 'Off Watch'}
					</span>
				</div>
			{/each}
		</div>

		<div class="card schedule">
			<h2>Watch Schedule</h2>
			<div class="schedule-list">
				{#each schedule.slice(0, 6) as watch}
					<div class="watch-slot" class:current={watch.current}>
						<span class="time">{watch.start}</span>
						<span class="crew">{watch.crew.join(', ')}</span>
					</div>
				{/each}
			</div>
			<a href="/crew/watch" class="link">View Full Schedule →</a>
		</div>
	</div>

	<div class="sections">
		<a href="/crew/watch" class="section">
			<span class="icon">⏰</span>
			<span>Watch Schedule</span>
		</a>
		<a href="/crew/tasks" class="section">
			<span class="icon">📋</span>
			<span>Task Assignment</span>
		</a>
	</div>
</div>

<style>
	.crew-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.btn { padding: 0.5rem 1rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; margin-bottom: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.watch-info { text-align: center; }
	.watch-info .time { display: block; font-size: 1.5rem; font-weight: bold; margin-bottom: 0.5rem; }
	.crew-on-watch { display: flex; gap: 0.5rem; justify-content: center; }
	.person { padding: 0.25rem 0.75rem; background: #0066ff; border-radius: 1rem; }
	.empty { text-align: center; opacity: 0.5; }
	.crew-member { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; margin-bottom: 0.5rem; }
	.avatar { font-size: 1.5rem; }
	.info { flex: 1; display: flex; flex-direction: column; }
	.name { font-weight: bold; }
	.role { font-size: 0.8rem; opacity: 0.7; }
	.status { font-size: 0.8rem; padding: 0.25rem 0.5rem; border-radius: 0.25rem; background: #333; }
	.status.on-watch { background: #00cc66; color: white; }
	.schedule-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.watch-slot { display: flex; justify-content: space-between; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; }
	.watch-slot.current { border-left: 3px solid #00cc66; }
	.link { display: block; text-align: center; margin-top: 1rem; color: #0066ff; text-decoration: none; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.5rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.section .icon { font-size: 2rem; }
</style>
