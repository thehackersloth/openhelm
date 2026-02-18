<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface CrewMember {
		id: string;
		name: string;
		role: 'captain' | 'mate' | 'crew';
		color: string;
	}

	interface WatchPeriod {
		id: string;
		start: Date;
		end: Date;
		crew: string[];
		type: 'watch' | 'standby' | 'rest';
	}

	interface WatchSchedule {
		id: string;
		name: string;
		pattern: 'traditional' | 'swedish' | 'custom';
		periods: WatchPeriod[];
	}

	let crew: CrewMember[] = [
		{ id: '1', name: 'Sarah', role: 'captain', color: '#ff6b6b' },
		{ id: '2', name: 'Mike', role: 'mate', color: '#4ecdc4' },
		{ id: '3', name: 'Alex', role: 'crew', color: '#ffe66d' },
		{ id: '4', name: 'Jamie', role: 'crew', color: '#95e1d3' }
	];

	let schedules: WatchSchedule[] = [
		{
			id: 'traditional',
			name: 'Traditional 4-on/4-off',
			pattern: 'traditional',
			periods: []
		},
		{
			id: 'swedish',
			name: 'Swedish Watch (5-5-4-4-3-3)',
			pattern: 'swedish',
			periods: []
		}
	];

	let activeSchedule = schedules[0];
	let watchPeriods: WatchPeriod[] = [];
	let currentTime = new Date();
	let selectedDay = new Date();

	let ws: WebSocket | null = null;

	onMount(() => {
		generateWatchPeriods();
		connectWebSocket();
		const interval = setInterval(() => {
			currentTime = new Date();
		}, 60000);
		return () => clearInterval(interval);
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/watch`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.crew) crew = data.crew;
				if (data.schedule) activeSchedule = data.schedule;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function generateWatchPeriods() {
		const periods: WatchPeriod[] = [];
		const baseTime = new Date(selectedDay);
		baseTime.setHours(0, 0, 0, 0);

		if (activeSchedule.pattern === 'traditional') {
			// 4-on/4-off pattern
			const watchLength = 4 * 60 * 60 * 1000;
			for (let i = 0; i < 6; i++) {
				const start = new Date(baseTime.getTime() + i * watchLength);
				const end = new Date(start.getTime() + watchLength);
				const crewPair = i % 2 === 0 ? [crew[0].id, crew[2].id] : [crew[1].id, crew[3].id];
				periods.push({
					id: `watch-${i}`,
					start,
					end,
					crew: crewPair,
					type: 'watch'
				});
			}
		} else if (activeSchedule.pattern === 'swedish') {
			// Swedish watch: 5-5-4-4-3-3
			const lengths = [5, 5, 4, 4, 3, 3];
			let offset = 0;
			lengths.forEach((hours, i) => {
				const start = new Date(baseTime.getTime() + offset * 60 * 60 * 1000);
				const end = new Date(start.getTime() + hours * 60 * 60 * 1000);
				const crewPair = i % 2 === 0 ? [crew[0].id, crew[2].id] : [crew[1].id, crew[3].id];
				periods.push({
					id: `watch-${i}`,
					start,
					end,
					crew: crewPair,
					type: 'watch'
				});
				offset += hours;
			});
		}

		watchPeriods = periods;
	}

	function setSchedule(schedule: WatchSchedule) {
		activeSchedule = schedule;
		generateWatchPeriods();
		ws?.send(JSON.stringify({ action: 'setSchedule', scheduleId: schedule.id }));
	}

	function changeDay(delta: number) {
		selectedDay = new Date(selectedDay.getTime() + delta * 24 * 60 * 60 * 1000);
		generateWatchPeriods();
	}

	function getCrewById(id: string): CrewMember | undefined {
		return crew.find(c => c.id === id);
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false });
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
	}

	function formatDuration(start: Date, end: Date): string {
		const hours = (end.getTime() - start.getTime()) / 3600000;
		return `${hours}h`;
	}

	function isCurrentWatch(period: WatchPeriod): boolean {
		return currentTime >= period.start && currentTime < period.end;
	}

	function isPastWatch(period: WatchPeriod): boolean {
		return currentTime >= period.end;
	}

	$: currentWatch = watchPeriods.find(p => isCurrentWatch(p));
	$: nextWatch = watchPeriods.find(p => p.start > currentTime);
	$: timeUntilNextWatch = nextWatch ? Math.round((nextWatch.start.getTime() - currentTime.getTime()) / 60000) : 0;
</script>

<svelte:head>
	<title>Watch Schedule - OpenHelm</title>
</svelte:head>

<div class="watch-page">
	<header>
		<h1>Watch Schedule</h1>
		<div class="current-time">{formatTime(currentTime)}</div>
	</header>

	<div class="watch-grid">
		<!-- Current Watch Status -->
		<section class="card current-card">
			<h2>On Watch Now</h2>
			{#if currentWatch}
				<div class="current-watch">
					<div class="watch-crew">
						{#each currentWatch.crew as crewId}
							{@const member = getCrewById(crewId)}
							{#if member}
								<div class="crew-badge" style="background: {member.color}">
									<span class="crew-name">{member.name}</span>
									<span class="crew-role">{member.role}</span>
								</div>
							{/if}
						{/each}
					</div>
					<div class="watch-times">
						<span class="time-range">{formatTime(currentWatch.start)} - {formatTime(currentWatch.end)}</span>
						<span class="time-remaining">
							{Math.round((currentWatch.end.getTime() - currentTime.getTime()) / 60000)} min remaining
						</span>
					</div>
				</div>
			{:else}
				<div class="no-watch">No active watch</div>
			{/if}

			{#if nextWatch}
				<div class="next-watch">
					<span class="label">Next Watch</span>
					<div class="next-crew">
						{#each nextWatch.crew as crewId}
							{@const member = getCrewById(crewId)}
							{#if member}
								<span class="next-crew-name" style="color: {member.color}">{member.name}</span>
							{/if}
						{/each}
					</div>
					<span class="next-time">in {timeUntilNextWatch} min</span>
				</div>
			{/if}
		</section>

		<!-- Schedule Pattern -->
		<section class="card pattern-card">
			<h2>Watch Pattern</h2>
			<div class="patterns-list">
				{#each schedules as schedule}
					<button
						class="pattern-option"
						class:selected={activeSchedule.id === schedule.id}
						on:click={() => setSchedule(schedule)}
					>
						<span class="pattern-name">{schedule.name}</span>
					</button>
				{/each}
			</div>
		</section>

		<!-- Crew -->
		<section class="card crew-card">
			<h2>Crew</h2>
			<div class="crew-list">
				{#each crew as member}
					<div class="crew-row">
						<div class="crew-color" style="background: {member.color}"></div>
						<span class="crew-name">{member.name}</span>
						<span class="crew-role">{member.role}</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Day Schedule -->
		<section class="card schedule-card">
			<div class="schedule-header">
				<button class="nav-btn" on:click={() => changeDay(-1)}>←</button>
				<h2>{formatDate(selectedDay)}</h2>
				<button class="nav-btn" on:click={() => changeDay(1)}>→</button>
			</div>
			<div class="timeline">
				<div class="hour-markers">
					{#each [0, 4, 8, 12, 16, 20, 24] as hour}
						<span class="hour-mark" style="left: {(hour / 24) * 100}%">{hour.toString().padStart(2, '0')}:00</span>
					{/each}
				</div>
				<div class="watches-bar">
					{#each watchPeriods as period}
						{@const start = (period.start.getHours() + period.start.getMinutes() / 60) / 24 * 100}
						{@const width = (period.end.getTime() - period.start.getTime()) / (24 * 60 * 60 * 1000) * 100}
						<div
							class="watch-block"
							class:current={isCurrentWatch(period)}
							class:past={isPastWatch(period)}
							style="left: {start}%; width: {width}%"
						>
							<div class="watch-colors">
								{#each period.crew as crewId}
									{@const member = getCrewById(crewId)}
									{#if member}
										<div class="color-stripe" style="background: {member.color}"></div>
									{/if}
								{/each}
							</div>
						</div>
					{/each}
					<!-- Current time marker -->
					{#if selectedDay.toDateString() === currentTime.toDateString()}
						{@const nowPosition = (currentTime.getHours() + currentTime.getMinutes() / 60) / 24 * 100}
						<div class="now-marker" style="left: {nowPosition}%"></div>
					{/if}
				</div>
			</div>
			<div class="schedule-list">
				{#each watchPeriods as period}
					<div class="schedule-row" class:current={isCurrentWatch(period)} class:past={isPastWatch(period)}>
						<span class="schedule-time">{formatTime(period.start)} - {formatTime(period.end)}</span>
						<span class="schedule-duration">{formatDuration(period.start, period.end)}</span>
						<div class="schedule-crew">
							{#each period.crew as crewId}
								{@const member = getCrewById(crewId)}
								{#if member}
									<span class="crew-chip" style="background: {member.color}">{member.name}</span>
								{/if}
							{/each}
						</div>
					</div>
				{/each}
			</div>
		</section>

		<!-- Statistics -->
		<section class="card stats-card">
			<h2>Watch Statistics (7 days)</h2>
			<div class="stats-grid">
				{#each crew as member}
					<div class="stat-row">
						<div class="stat-color" style="background: {member.color}"></div>
						<span class="stat-name">{member.name}</span>
						<span class="stat-hours">42h</span>
						<div class="stat-bar">
							<div class="stat-fill" style="width: {42 / 56 * 100}%; background: {member.color}"></div>
						</div>
					</div>
				{/each}
			</div>
		</section>
	</div>
</div>

<style>
	.watch-page { padding: 1rem; max-width: 1400px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }
	.current-time { font-size: 1.5rem; font-family: monospace; font-weight: bold; }

	.watch-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Current Watch */
	.current-card { grid-column: span 2; }
	.current-watch { display: flex; justify-content: space-between; align-items: center; padding: 1rem; background: var(--color-bg-primary); border-radius: 0.5rem; margin-bottom: 1rem; }
	.watch-crew { display: flex; gap: 0.75rem; }
	.crew-badge { padding: 0.75rem 1.25rem; border-radius: 0.5rem; display: flex; flex-direction: column; align-items: center; }
	.crew-badge .crew-name { font-weight: bold; font-size: 1.125rem; color: #000; }
	.crew-badge .crew-role { font-size: 0.625rem; text-transform: uppercase; color: #333; }
	.watch-times { text-align: right; }
	.time-range { display: block; font-size: 1.25rem; font-family: monospace; }
	.time-remaining { font-size: 0.875rem; color: var(--color-success); }
	.no-watch { padding: 2rem; text-align: center; color: var(--color-text-secondary); }
	.next-watch { display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--color-bg-tertiary); border-radius: 0.25rem; }
	.next-watch .label { font-size: 0.75rem; color: var(--color-text-secondary); text-transform: uppercase; }
	.next-crew { display: flex; gap: 0.5rem; }
	.next-crew-name { font-weight: 500; }
	.next-time { margin-left: auto; font-size: 0.875rem; color: var(--color-text-secondary); }

	/* Patterns */
	.patterns-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.pattern-option { padding: 0.75rem; background: var(--color-bg-primary); border: 2px solid var(--color-border); border-radius: 0.25rem; cursor: pointer; text-align: left; width: 100%; }
	.pattern-option.selected { border-color: var(--color-accent); }
	.pattern-name { color: var(--color-text-primary); }

	/* Crew */
	.crew-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.crew-row { display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; }
	.crew-color { width: 12px; height: 12px; border-radius: 50%; }
	.crew-row .crew-name { flex: 1; }
	.crew-row .crew-role { font-size: 0.75rem; color: var(--color-text-secondary); text-transform: capitalize; }

	/* Schedule */
	.schedule-card { grid-column: span 2; }
	.schedule-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.schedule-header h2 { margin: 0; }
	.nav-btn { padding: 0.25rem 0.75rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }

	.timeline { position: relative; margin-bottom: 1.5rem; }
	.hour-markers { position: relative; height: 20px; }
	.hour-mark { position: absolute; font-size: 0.625rem; color: var(--color-text-secondary); transform: translateX(-50%); }
	.watches-bar { height: 40px; background: var(--color-bg-tertiary); border-radius: 0.25rem; position: relative; overflow: hidden; }
	.watch-block { position: absolute; top: 0; height: 100%; overflow: hidden; border-radius: 0.25rem; }
	.watch-block.past { opacity: 0.4; }
	.watch-block.current { box-shadow: 0 0 0 2px var(--color-accent); }
	.watch-colors { display: flex; height: 100%; }
	.color-stripe { flex: 1; }
	.now-marker { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--color-success); z-index: 10; }

	.schedule-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.schedule-row { display: grid; grid-template-columns: 140px 40px 1fr; gap: 1rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; align-items: center; }
	.schedule-row.past { opacity: 0.5; }
	.schedule-row.current { border-left: 3px solid var(--color-success); }
	.schedule-time { font-family: monospace; font-size: 0.875rem; }
	.schedule-duration { font-size: 0.75rem; color: var(--color-text-secondary); }
	.schedule-crew { display: flex; gap: 0.5rem; }
	.crew-chip { padding: 0.25rem 0.5rem; border-radius: 0.25rem; font-size: 0.75rem; color: #000; font-weight: 500; }

	/* Stats */
	.stats-grid { display: flex; flex-direction: column; gap: 0.5rem; }
	.stat-row { display: grid; grid-template-columns: 16px 80px 50px 1fr; gap: 0.75rem; align-items: center; }
	.stat-color { width: 12px; height: 12px; border-radius: 50%; }
	.stat-hours { font-family: monospace; text-align: right; }
	.stat-bar { height: 8px; background: var(--color-bg-tertiary); border-radius: 4px; overflow: hidden; }
	.stat-fill { height: 100%; }

	@media (max-width: 1000px) {
		.watch-grid { grid-template-columns: 1fr 1fr; }
		.current-card, .schedule-card { grid-column: span 2; }
	}
	@media (max-width: 700px) {
		.watch-grid { grid-template-columns: 1fr; }
		.current-card, .schedule-card { grid-column: span 1; }
	}
</style>
