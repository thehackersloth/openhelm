<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { position, depth, wind, heading, speed, aisTargets } from '$lib/stores/signalk.js';

	interface RecordingSession {
		id: string;
		startTime: string;
		endTime: string | null;
		duration: string;
		size: string;
		dataPoints: number;
		status: 'recording' | 'completed' | 'archived';
	}

	interface DataChannel {
		id: string;
		name: string;
		source: string;
		rate: string;
		status: 'active' | 'inactive' | 'error';
		lastValue: string;
		lastUpdate: number;
	}

	let isRecording = false;
	let recordingStartTime: Date | null = null;
	let recordingDuration = '00:00:00';
	let storageUsed = 0;
	let storageTotal = 128;
	let dataRate = 0; // KB/s

	let sessions: RecordingSession[] = [];

	let dataChannels: DataChannel[] = [];

	let selectedSession: RecordingSession | null = null;
	let updateInterval: ReturnType<typeof setInterval>;

	// Subscribe to Signal K stores and update data channels
	function updateDataChannels() {
		const now = Date.now();
		dataChannels = [
			{
				id: 'gps',
				name: 'GPS Position',
				source: 'Signal K',
				rate: '1 Hz',
				status: $position.lat !== null ? 'active' : 'inactive',
				lastValue: $position.lat !== null ? `${$position.lat.toFixed(4)}°N, ${Math.abs($position.lon || 0).toFixed(4)}°W` : 'No fix',
				lastUpdate: $position.timestamp?.getTime() || 0
			},
			{
				id: 'depth',
				name: 'Depth',
				source: 'Signal K',
				rate: '2 Hz',
				status: $depth.below !== null ? 'active' : 'inactive',
				lastValue: $depth.below !== null ? `${$depth.below.toFixed(1)} m` : 'No data',
				lastUpdate: $depth.timestamp?.getTime() || 0
			},
			{
				id: 'wind',
				name: 'Wind',
				source: 'Signal K',
				rate: '1 Hz',
				status: $wind.speed !== null ? 'active' : 'inactive',
				lastValue: $wind.speed !== null ? `${$wind.speed.toFixed(1)} kts @ ${Math.round($wind.angle || 0)}°` : 'No data',
				lastUpdate: $wind.timestamp?.getTime() || 0
			},
			{
				id: 'heading',
				name: 'Heading',
				source: 'Signal K',
				rate: '10 Hz',
				status: ($heading.magnetic !== null || $heading.true !== null) ? 'active' : 'inactive',
				lastValue: ($heading.magnetic ?? $heading.true) !== null ? `${Math.round($heading.magnetic ?? $heading.true ?? 0)}°T` : 'No data',
				lastUpdate: $heading.timestamp?.getTime() || 0
			},
			{
				id: 'speed',
				name: 'Speed',
				source: 'Signal K',
				rate: '1 Hz',
				status: $speed.sog !== null ? 'active' : 'inactive',
				lastValue: $speed.sog !== null ? `${$speed.sog.toFixed(1)} kts` : 'No data',
				lastUpdate: $speed.timestamp?.getTime() || 0
			},
			{
				id: 'ais',
				name: 'AIS Messages',
				source: 'Signal K',
				rate: 'Variable',
				status: $aisTargets.size > 0 ? 'active' : 'inactive',
				lastValue: `${$aisTargets.size} targets`,
				lastUpdate: now
			},
			{
				id: 'engine',
				name: 'Engine Data',
				source: 'NMEA 2000',
				rate: '0.5 Hz',
				status: 'inactive',
				lastValue: 'Not connected',
				lastUpdate: 0
			},
			{
				id: 'tanks',
				name: 'Tank Levels',
				source: 'Signal K',
				rate: '0.1 Hz',
				status: 'inactive',
				lastValue: 'Not connected',
				lastUpdate: 0
			},
			{
				id: 'radar',
				name: 'Radar Tracks',
				source: 'Radar',
				rate: '0.5 Hz',
				status: 'inactive',
				lastValue: 'Not connected',
				lastUpdate: 0
			},
			{
				id: 'audio',
				name: 'VHF Audio',
				source: 'VHF Radio',
				rate: '8 kHz',
				status: 'inactive',
				lastValue: 'Not connected',
				lastUpdate: 0
			}
		];
	}

	onMount(() => {
		updateDataChannels();

		updateInterval = setInterval(() => {
			// Update recording duration
			if (isRecording && recordingStartTime) {
				const elapsed = Math.floor((Date.now() - recordingStartTime.getTime()) / 1000);
				const hours = Math.floor(elapsed / 3600);
				const minutes = Math.floor((elapsed % 3600) / 60);
				const secs = elapsed % 60;
				recordingDuration = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;

				// Calculate data rate based on active channels
				dataRate = activeChannels * 0.3;
				storageUsed = Math.min(storageTotal, storageUsed + (dataRate / 1024) * 0.001);
			}

			// Update data channels from Signal K
			updateDataChannels();
		}, 1000);
	});

	onDestroy(() => {
		if (updateInterval) {
			clearInterval(updateInterval);
		}
	});

	function toggleRecording() {
		if (!isRecording) {
			// Start recording
			isRecording = true;
			recordingStartTime = new Date();
			recordingDuration = '00:00:00';
		} else {
			// Stop recording - save session
			isRecording = false;
			if (recordingStartTime) {
				const endTime = new Date();
				const elapsed = Math.floor((endTime.getTime() - recordingStartTime.getTime()) / 1000);
				const sessionId = `rec-${String(sessions.length + 1).padStart(3, '0')}`;

				sessions = [{
					id: sessionId,
					startTime: recordingStartTime.toISOString().replace('T', ' ').slice(0, 19),
					endTime: endTime.toISOString().replace('T', ' ').slice(0, 19),
					duration: recordingDuration,
					size: `${(storageUsed * 10).toFixed(1)} MB`,
					dataPoints: elapsed * activeChannels * 2,
					status: 'completed'
				}, ...sessions];

				recordingStartTime = null;
			}
		}
	}

	function formatTime(timestamp: number): string {
		if (timestamp === 0) return 'Never';
		const seconds = Math.floor((Date.now() - timestamp) / 1000);
		if (seconds < 1) return 'Now';
		if (seconds < 60) return `${seconds}s ago`;
		return `${Math.floor(seconds / 60)}m ago`;
	}

	function getStatusClass(status: string): string {
		switch (status) {
			case 'active':
			case 'recording':
				return 'status-active';
			case 'completed':
			case 'inactive':
				return 'status-inactive';
			case 'error':
				return 'status-error';
			case 'archived':
				return 'status-archived';
			default:
				return '';
		}
	}

	function downloadSession(session: RecordingSession) {
		alert(`Downloading session ${session.id}...`);
	}

	function deleteSession(session: RecordingSession) {
		if (confirm(`Delete session ${session.id}? This cannot be undone.`)) {
			sessions = sessions.filter(s => s.id !== session.id);
		}
	}

	function exportData() {
		alert('Opening export wizard...');
	}

	$: storagePercent = (storageUsed / storageTotal) * 100;
	$: activeChannels = dataChannels.filter(ch => ch.status === 'active').length;
</script>

<svelte:head>
	<title>Voyage Data Recorder - OpenHelm</title>
</svelte:head>

<div class="vdr-page">
	<header class="page-header">
		<div class="title-section">
			<h1>Voyage Data Recorder</h1>
			<span class="subtitle">IMO-compliant data recording system</span>
		</div>
		<div class="header-actions">
			<button class="btn" on:click={exportData}>
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
					<polyline points="7 10 12 15 17 10"></polyline>
					<line x1="12" y1="15" x2="12" y2="3"></line>
				</svg>
				Export Data
			</button>
		</div>
	</header>

	<!-- Recording Status Panel -->
	<div class="status-panel" class:recording={isRecording}>
		<div class="recording-status">
			<div class="status-indicator" class:active={isRecording}>
				<span class="indicator-dot"></span>
				<span class="indicator-text">{isRecording ? 'RECORDING' : 'STOPPED'}</span>
			</div>
			<div class="recording-time">
				<span class="time-value">{recordingDuration}</span>
				<span class="time-label">Duration</span>
			</div>
		</div>

		<div class="status-metrics">
			<div class="metric">
				<span class="metric-value">{activeChannels}/{dataChannels.length}</span>
				<span class="metric-label">Active Channels</span>
			</div>
			<div class="metric">
				<span class="metric-value">{dataRate.toFixed(1)} KB/s</span>
				<span class="metric-label">Data Rate</span>
			</div>
			<div class="metric storage">
				<div class="storage-bar">
					<div class="storage-fill" style="width: {storagePercent}%"></div>
				</div>
				<span class="metric-value">{storageUsed.toFixed(1)} / {storageTotal} GB</span>
				<span class="metric-label">Storage Used</span>
			</div>
		</div>

		<button class="record-toggle" class:recording={isRecording} on:click={toggleRecording}>
			{#if isRecording}
				<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
					<rect x="6" y="6" width="12" height="12" rx="2"></rect>
				</svg>
				<span>Stop Recording</span>
			{:else}
				<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
					<circle cx="12" cy="12" r="8"></circle>
				</svg>
				<span>Start Recording</span>
			{/if}
		</button>
	</div>

	<div class="content-grid">
		<!-- Data Channels -->
		<section class="channels-section card">
			<div class="section-header">
				<h2>Data Channels</h2>
				<span class="channel-count">{activeChannels} active</span>
			</div>

			<div class="channels-list">
				{#each dataChannels as channel}
					<div class="channel-row" class:inactive={channel.status !== 'active'}>
						<div class="channel-status">
							<span class="status-dot {getStatusClass(channel.status)}"></span>
						</div>
						<div class="channel-info">
							<span class="channel-name">{channel.name}</span>
							<span class="channel-source">{channel.source} @ {channel.rate}</span>
						</div>
						<div class="channel-value">
							<span class="value-text">{channel.lastValue}</span>
							<span class="value-time">{formatTime(channel.lastUpdate)}</span>
						</div>
					</div>
				{/each}
			</div>
		</section>

		<!-- Recording History -->
		<section class="history-section card">
			<div class="section-header">
				<h2>Recording History</h2>
				<span class="session-count">{sessions.length} sessions</span>
			</div>

			<div class="sessions-list">
				{#each sessions as session}
					<div class="session-row">
						<div class="session-info">
							<div class="session-header">
								<span class="session-id">{session.id}</span>
								<span class="session-status {getStatusClass(session.status)}">{session.status}</span>
							</div>
							<div class="session-time">
								<span>{session.startTime}</span>
								{#if session.endTime}
									<span class="arrow">→</span>
									<span>{session.endTime}</span>
								{/if}
							</div>
						</div>
						<div class="session-stats">
							<div class="stat">
								<span class="stat-value">{session.duration}</span>
								<span class="stat-label">Duration</span>
							</div>
							<div class="stat">
								<span class="stat-value">{session.size}</span>
								<span class="stat-label">Size</span>
							</div>
							<div class="stat">
								<span class="stat-value">{(session.dataPoints / 1000000).toFixed(1)}M</span>
								<span class="stat-label">Points</span>
							</div>
						</div>
						<div class="session-actions">
							<button class="action-btn" title="Download" on:click={() => downloadSession(session)}>
								<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
									<polyline points="7 10 12 15 17 10"></polyline>
									<line x1="12" y1="15" x2="12" y2="3"></line>
								</svg>
							</button>
							<button class="action-btn" title="Playback">
								<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<polygon points="5 3 19 12 5 21 5 3"></polygon>
								</svg>
							</button>
							<button class="action-btn danger" title="Delete" on:click={() => deleteSession(session)}>
								<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<polyline points="3 6 5 6 21 6"></polyline>
									<path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
								</svg>
							</button>
						</div>
					</div>
				{/each}
			</div>
		</section>
	</div>

	<!-- Quick Stats -->
	<div class="quick-stats">
		<div class="stat-card">
			<div class="stat-icon">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<circle cx="12" cy="12" r="10"></circle>
					<polyline points="12 6 12 12 16 14"></polyline>
				</svg>
			</div>
			<div class="stat-content">
				<span class="stat-value">847</span>
				<span class="stat-label">Hours Recorded</span>
			</div>
		</div>
		<div class="stat-card">
			<div class="stat-icon">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path>
				</svg>
			</div>
			<div class="stat-content">
				<span class="stat-value">58.4 GB</span>
				<span class="stat-label">Total Data</span>
			</div>
		</div>
		<div class="stat-card">
			<div class="stat-icon">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
					<polyline points="22 4 12 14.01 9 11.01"></polyline>
				</svg>
			</div>
			<div class="stat-content">
				<span class="stat-value">99.7%</span>
				<span class="stat-label">Data Integrity</span>
			</div>
		</div>
		<div class="stat-card">
			<div class="stat-icon">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
					<line x1="16" y1="2" x2="16" y2="6"></line>
					<line x1="8" y1="2" x2="8" y2="6"></line>
					<line x1="3" y1="10" x2="21" y2="10"></line>
				</svg>
			</div>
			<div class="stat-content">
				<span class="stat-value">30 Days</span>
				<span class="stat-label">Retention Period</span>
			</div>
		</div>
	</div>
</div>

<style>
	.vdr-page {
		display: flex;
		flex-direction: column;
		gap: 1rem;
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

	.subtitle {
		font-size: 0.875rem;
		color: var(--color-text-muted);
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
	}

	.btn:hover {
		background-color: var(--color-bg-hover);
	}

	.status-panel {
		display: grid;
		grid-template-columns: 1fr auto auto;
		gap: 2rem;
		align-items: center;
		padding: 1.5rem;
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
	}

	.status-panel.recording {
		border-color: var(--color-danger);
		box-shadow: 0 0 20px rgba(248, 81, 73, 0.1);
	}

	@media (max-width: 768px) {
		.status-panel {
			grid-template-columns: 1fr;
			text-align: center;
		}
	}

	.recording-status {
		display: flex;
		align-items: center;
		gap: 1.5rem;
	}

	.status-indicator {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.indicator-dot {
		width: 12px;
		height: 12px;
		border-radius: 50%;
		background-color: var(--color-text-muted);
	}

	.status-indicator.active .indicator-dot {
		background-color: var(--color-danger);
		animation: pulse-dot 1.5s infinite;
	}

	@keyframes pulse-dot {
		0%, 100% { opacity: 1; transform: scale(1); }
		50% { opacity: 0.5; transform: scale(1.2); }
	}

	.indicator-text {
		font-size: 0.875rem;
		font-weight: 600;
		letter-spacing: 0.05em;
	}

	.recording-time {
		display: flex;
		flex-direction: column;
	}

	.time-value {
		font-family: var(--font-mono);
		font-size: 1.5rem;
		font-weight: 700;
		color: var(--color-text-primary);
	}

	.time-label {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.status-metrics {
		display: flex;
		gap: 2rem;
	}

	.metric {
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.metric-value {
		font-family: var(--font-mono);
		font-size: 1rem;
		font-weight: 600;
		color: var(--color-text-primary);
	}

	.metric-label {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.metric.storage {
		min-width: 120px;
	}

	.storage-bar {
		width: 100%;
		height: 6px;
		background-color: var(--color-bg-secondary);
		border-radius: 3px;
		overflow: hidden;
		margin-bottom: 0.25rem;
	}

	.storage-fill {
		height: 100%;
		background-color: var(--color-accent);
		border-radius: 3px;
		transition: width 0.3s ease;
	}

	.record-toggle {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.75rem 1.5rem;
		background-color: var(--color-bg-secondary);
		border: 2px solid var(--color-border);
		border-radius: var(--radius-md);
		color: var(--color-text-primary);
		font-size: 0.875rem;
		font-weight: 600;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.record-toggle.recording {
		background-color: rgba(248, 81, 73, 0.1);
		border-color: var(--color-danger);
		color: var(--color-danger);
	}

	.record-toggle:hover {
		background-color: var(--color-bg-hover);
	}

	.content-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 1rem;
	}

	@media (max-width: 1024px) {
		.content-grid {
			grid-template-columns: 1fr;
		}
	}

	.card {
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		padding: 1rem;
	}

	.section-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1rem;
		padding-bottom: 0.75rem;
		border-bottom: 1px solid var(--color-border);
	}

	.section-header h2 {
		font-size: 1rem;
		font-weight: 600;
		margin: 0;
	}

	.channel-count, .session-count {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.channels-list {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		max-height: 400px;
		overflow-y: auto;
	}

	.channel-row {
		display: grid;
		grid-template-columns: 24px 1fr 1fr;
		gap: 0.75rem;
		align-items: center;
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.channel-row.inactive {
		opacity: 0.5;
	}

	.status-dot {
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}

	.status-dot.status-active {
		background-color: var(--color-success);
	}

	.status-dot.status-inactive {
		background-color: var(--color-text-muted);
	}

	.status-dot.status-error {
		background-color: var(--color-danger);
	}

	.channel-info {
		display: flex;
		flex-direction: column;
	}

	.channel-name {
		font-size: 0.875rem;
		font-weight: 500;
		color: var(--color-text-primary);
	}

	.channel-source {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.channel-value {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
	}

	.value-text {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		color: var(--color-text-primary);
	}

	.value-time {
		font-size: 0.625rem;
		color: var(--color-text-muted);
	}

	.sessions-list {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
		max-height: 400px;
		overflow-y: auto;
	}

	.session-row {
		display: grid;
		grid-template-columns: 1fr auto auto;
		gap: 1rem;
		align-items: center;
		padding: 0.75rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.session-header {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.25rem;
	}

	.session-id {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		font-weight: 600;
		color: var(--color-text-primary);
	}

	.session-status {
		font-size: 0.625rem;
		padding: 0.125rem 0.375rem;
		border-radius: var(--radius-sm);
		text-transform: uppercase;
	}

	.session-status.status-active {
		background-color: rgba(63, 185, 80, 0.2);
		color: var(--color-success);
	}

	.session-status.status-inactive {
		background-color: rgba(88, 166, 255, 0.2);
		color: var(--color-accent);
	}

	.session-status.status-archived {
		background-color: rgba(139, 148, 158, 0.2);
		color: var(--color-text-muted);
	}

	.session-time {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.session-time .arrow {
		margin: 0 0.25rem;
	}

	.session-stats {
		display: flex;
		gap: 1rem;
	}

	.stat {
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.stat-value {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		font-weight: 600;
		color: var(--color-text-primary);
	}

	.stat-label {
		font-size: 0.625rem;
		color: var(--color-text-muted);
	}

	.session-actions {
		display: flex;
		gap: 0.25rem;
	}

	.action-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		background: none;
		border: 1px solid var(--color-border);
		border-radius: var(--radius-sm);
		color: var(--color-text-muted);
		cursor: pointer;
	}

	.action-btn:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.action-btn.danger:hover {
		background-color: rgba(248, 81, 73, 0.1);
		color: var(--color-danger);
		border-color: var(--color-danger);
	}

	.quick-stats {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
		gap: 1rem;
	}

	.stat-card {
		display: flex;
		align-items: center;
		gap: 1rem;
		padding: 1rem;
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
	}

	.stat-icon {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 48px;
		height: 48px;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
		color: var(--color-accent);
	}

	.stat-content {
		display: flex;
		flex-direction: column;
	}

	.stat-content .stat-value {
		font-size: 1.25rem;
	}
</style>
