<script>
	import { onMount } from 'svelte';

	let nodes = [
		{
			id: 'nav-node',
			name: 'Nav Node',
			description: 'Navigation computer running OpenCPN, Signal K',
			status: 'online',
			ip: '192.168.1.10',
			uptime: '5d 12h 34m',
			cpu: 23,
			memory: 45,
			disk: 32,
			temp: 52,
			services: [
				{ name: 'Signal K', status: 'running', port: 3000 },
				{ name: 'OpenCPN', status: 'running', port: 8080 },
				{ name: 'GPSD', status: 'running', port: 2947 },
				{ name: 'PyPilot', status: 'running', port: 8000 }
			]
		},
		{
			id: 'net-node',
			name: 'Net Node',
			description: 'Network router, WiFi AP, cellular gateway',
			status: 'online',
			ip: '192.168.1.1',
			uptime: '12d 8h 15m',
			cpu: 12,
			memory: 28,
			disk: 15,
			temp: 45,
			services: [
				{ name: 'DHCP Server', status: 'running', port: null },
				{ name: 'DNS', status: 'running', port: 53 },
				{ name: 'Tailscale', status: 'running', port: null },
				{ name: 'WiFi AP', status: 'running', port: null }
			]
		},
		{
			id: 'nas-node',
			name: 'NAS Node',
			description: 'Network storage, media server, backups',
			status: 'online',
			ip: '192.168.1.20',
			uptime: '30d 2h 45m',
			cpu: 8,
			memory: 62,
			disk: 78,
			temp: 38,
			services: [
				{ name: 'Samba', status: 'running', port: 445 },
				{ name: 'Syncthing', status: 'running', port: 8384 },
				{ name: 'Jellyfin', status: 'running', port: 8096 },
				{ name: 'Backup', status: 'running', port: null }
			]
		},
		{
			id: 'ai-node',
			name: 'AI Node',
			description: 'Computer vision, object detection, analytics',
			status: 'warning',
			ip: '192.168.1.30',
			uptime: '2d 6h 12m',
			cpu: 85,
			memory: 72,
			disk: 45,
			temp: 68,
			services: [
				{ name: 'Object Detection', status: 'running', port: 5000 },
				{ name: 'Camera Processor', status: 'running', port: 5001 },
				{ name: 'ML Inference', status: 'warning', port: 5002 },
				{ name: 'Analytics', status: 'stopped', port: 5003 }
			]
		}
	];

	let selectedNode = null;
	let mqttStatus = 'connected';
	let signalkStatus = 'connected';

	// Simulate metric updates
	onMount(() => {
		const interval = setInterval(() => {
			nodes = nodes.map(node => ({
				...node,
				cpu: Math.max(0, Math.min(100, node.cpu + (Math.random() - 0.5) * 10)),
				memory: Math.max(0, Math.min(100, node.memory + (Math.random() - 0.5) * 5)),
				temp: Math.max(30, Math.min(80, node.temp + (Math.random() - 0.5) * 2))
			}));
		}, 3000);

		return () => clearInterval(interval);
	});

	function selectNode(node) {
		selectedNode = selectedNode?.id === node.id ? null : node;
	}

	function getStatusClass(status) {
		switch (status) {
			case 'online':
			case 'running':
			case 'connected':
				return 'status-online';
			case 'warning':
				return 'status-warning';
			case 'offline':
			case 'stopped':
			case 'disconnected':
				return 'status-offline';
			default:
				return '';
		}
	}

	function getUsageColor(value) {
		if (value > 80) return 'var(--color-danger)';
		if (value > 60) return 'var(--color-warning)';
		return 'var(--color-success)';
	}
</script>

<svelte:head>
	<title>System - OpenHelm</title>
</svelte:head>

<div class="system-page">
	<div class="system-header">
		<h1>System Status</h1>
		<div class="global-status">
			<div class="status-item">
				<span class="status-indicator {getStatusClass(mqttStatus)}"></span>
				<span>MQTT</span>
			</div>
			<div class="status-item">
				<span class="status-indicator {getStatusClass(signalkStatus)}"></span>
				<span>Signal K</span>
			</div>
		</div>
	</div>

	<!-- Node Grid -->
	<div class="node-grid">
		{#each nodes as node}
			<button
				class="node-card"
				class:selected={selectedNode?.id === node.id}
				class:warning={node.status === 'warning'}
				class:offline={node.status === 'offline'}
				on:click={() => selectNode(node)}
			>
				<div class="node-header">
					<div class="node-title">
						<span class="status-indicator {getStatusClass(node.status)}"></span>
						<h3>{node.name}</h3>
					</div>
					<span class="node-ip">{node.ip}</span>
				</div>

				<p class="node-description">{node.description}</p>

				<div class="node-metrics">
					<div class="metric">
						<span class="metric-label">CPU</span>
						<div class="metric-bar">
							<div class="metric-fill" style="width: {node.cpu}%; background-color: {getUsageColor(node.cpu)}"></div>
						</div>
						<span class="metric-value">{Math.round(node.cpu)}%</span>
					</div>
					<div class="metric">
						<span class="metric-label">MEM</span>
						<div class="metric-bar">
							<div class="metric-fill" style="width: {node.memory}%; background-color: {getUsageColor(node.memory)}"></div>
						</div>
						<span class="metric-value">{Math.round(node.memory)}%</span>
					</div>
					<div class="metric">
						<span class="metric-label">DISK</span>
						<div class="metric-bar">
							<div class="metric-fill" style="width: {node.disk}%; background-color: {getUsageColor(node.disk)}"></div>
						</div>
						<span class="metric-value">{Math.round(node.disk)}%</span>
					</div>
				</div>

				<div class="node-footer">
					<span class="uptime">Uptime: {node.uptime}</span>
					<span class="temp">{Math.round(node.temp)}°C</span>
				</div>
			</button>
		{/each}
	</div>

	<!-- Selected Node Details -->
	{#if selectedNode}
		<section class="node-details card">
			<div class="details-header">
				<h2>{selectedNode.name} Details</h2>
				<button class="close-details" on:click={() => selectedNode = null}>
					<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<line x1="18" y1="6" x2="6" y2="18"></line>
						<line x1="6" y1="6" x2="18" y2="18"></line>
					</svg>
				</button>
			</div>

			<div class="details-grid">
				<div class="details-section">
					<h3>Services</h3>
					<div class="services-list">
						{#each selectedNode.services as service}
							<div class="service-item">
								<span class="status-indicator {getStatusClass(service.status)}"></span>
								<span class="service-name">{service.name}</span>
								{#if service.port}
									<span class="service-port">:{service.port}</span>
								{/if}
								<span class="service-status">{service.status}</span>
							</div>
						{/each}
					</div>
				</div>

				<div class="details-section">
					<h3>System Info</h3>
					<div class="info-list">
						<div class="info-item">
							<span class="info-label">IP Address</span>
							<span class="info-value">{selectedNode.ip}</span>
						</div>
						<div class="info-item">
							<span class="info-label">Uptime</span>
							<span class="info-value">{selectedNode.uptime}</span>
						</div>
						<div class="info-item">
							<span class="info-label">Temperature</span>
							<span class="info-value">{Math.round(selectedNode.temp)}°C</span>
						</div>
						<div class="info-item">
							<span class="info-label">Status</span>
							<span class="info-value status-badge {getStatusClass(selectedNode.status)}">{selectedNode.status}</span>
						</div>
					</div>
				</div>

				<div class="details-section">
					<h3>Resource Usage</h3>
					<div class="usage-charts">
						<div class="usage-chart">
							<div class="chart-ring" style="--percent: {selectedNode.cpu}; --color: {getUsageColor(selectedNode.cpu)}">
								<span class="chart-value">{Math.round(selectedNode.cpu)}%</span>
							</div>
							<span class="chart-label">CPU</span>
						</div>
						<div class="usage-chart">
							<div class="chart-ring" style="--percent: {selectedNode.memory}; --color: {getUsageColor(selectedNode.memory)}">
								<span class="chart-value">{Math.round(selectedNode.memory)}%</span>
							</div>
							<span class="chart-label">Memory</span>
						</div>
						<div class="usage-chart">
							<div class="chart-ring" style="--percent: {selectedNode.disk}; --color: {getUsageColor(selectedNode.disk)}">
								<span class="chart-value">{Math.round(selectedNode.disk)}%</span>
							</div>
							<span class="chart-label">Disk</span>
						</div>
					</div>
				</div>
			</div>

			<div class="details-actions">
				<button class="btn btn-primary">
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
						<path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
					</svg>
					SSH Connect
				</button>
				<button class="btn">
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<polyline points="1 4 1 10 7 10"></polyline>
						<path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
					</svg>
					Restart
				</button>
				<button class="btn">
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
						<polyline points="14 2 14 8 20 8"></polyline>
						<line x1="16" y1="13" x2="8" y2="13"></line>
						<line x1="16" y1="17" x2="8" y2="17"></line>
					</svg>
					View Logs
				</button>
			</div>
		</section>
	{/if}
</div>

<style>
	.system-page {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}

	.system-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
	}

	.system-header h1 {
		font-size: 1.25rem;
		font-weight: 600;
	}

	.global-status {
		display: flex;
		gap: 1rem;
	}

	.status-item {
		display: flex;
		align-items: center;
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.node-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
		gap: 1rem;
	}

	.node-card {
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		padding: 1rem;
		text-align: left;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.node-card:hover {
		border-color: var(--color-accent);
	}

	.node-card.selected {
		border-color: var(--color-accent);
		box-shadow: 0 0 0 1px var(--color-accent);
	}

	.node-card.warning {
		border-color: var(--color-warning);
	}

	.node-card.offline {
		opacity: 0.6;
	}

	.node-header {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		margin-bottom: 0.5rem;
	}

	.node-title {
		display: flex;
		align-items: center;
	}

	.node-title h3 {
		font-size: 1rem;
		font-weight: 600;
	}

	.node-ip {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.node-description {
		font-size: 0.75rem;
		color: var(--color-text-muted);
		margin-bottom: 1rem;
	}

	.node-metrics {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		margin-bottom: 0.75rem;
	}

	.metric {
		display: grid;
		grid-template-columns: 40px 1fr 40px;
		align-items: center;
		gap: 0.5rem;
	}

	.metric-label {
		font-size: 0.625rem;
		color: var(--color-text-muted);
		text-transform: uppercase;
	}

	.metric-bar {
		height: 6px;
		background-color: var(--color-bg-secondary);
		border-radius: 3px;
		overflow: hidden;
	}

	.metric-fill {
		height: 100%;
		border-radius: 3px;
		transition: width 0.3s ease;
	}

	.metric-value {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-text-secondary);
		text-align: right;
	}

	.node-footer {
		display: flex;
		justify-content: space-between;
		padding-top: 0.5rem;
		border-top: 1px solid var(--color-border);
	}

	.uptime {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.temp {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.node-details {
		margin-top: 0.5rem;
	}

	.details-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1rem;
	}

	.details-header h2 {
		font-size: 1.125rem;
		font-weight: 600;
	}

	.close-details {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		background: none;
		border: none;
		color: var(--color-text-muted);
		border-radius: var(--radius-sm);
	}

	.close-details:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.details-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
		gap: 1.5rem;
		margin-bottom: 1rem;
	}

	.details-section h3 {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--color-text-secondary);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		margin-bottom: 0.75rem;
	}

	.services-list {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.service-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.service-name {
		flex: 1;
		font-size: 0.875rem;
	}

	.service-port {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.service-status {
		font-size: 0.625rem;
		color: var(--color-text-muted);
		text-transform: uppercase;
	}

	.info-list {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.info-item {
		display: flex;
		justify-content: space-between;
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.info-label {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.info-value {
		font-family: var(--font-mono);
		font-size: 0.875rem;
	}

	.status-badge {
		padding: 0.125rem 0.375rem;
		border-radius: var(--radius-sm);
		font-size: 0.625rem;
		text-transform: uppercase;
	}

	.status-badge.status-online {
		background-color: rgba(63, 185, 80, 0.2);
		color: var(--color-success);
	}

	.status-badge.status-warning {
		background-color: rgba(210, 153, 34, 0.2);
		color: var(--color-warning);
	}

	.status-badge.status-offline {
		background-color: rgba(248, 81, 73, 0.2);
		color: var(--color-danger);
	}

	.usage-charts {
		display: flex;
		justify-content: space-around;
		gap: 1rem;
	}

	.usage-chart {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.5rem;
	}

	.chart-ring {
		position: relative;
		width: 60px;
		height: 60px;
		border-radius: 50%;
		background: conic-gradient(
			var(--color) calc(var(--percent) * 1%),
			var(--color-bg-secondary) calc(var(--percent) * 1%)
		);
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.chart-ring::before {
		content: '';
		position: absolute;
		width: 45px;
		height: 45px;
		border-radius: 50%;
		background-color: var(--color-bg-card);
	}

	.chart-value {
		position: relative;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
	}

	.chart-label {
		font-size: 0.625rem;
		color: var(--color-text-muted);
		text-transform: uppercase;
	}

	.details-actions {
		display: flex;
		gap: 0.5rem;
		padding-top: 1rem;
		border-top: 1px solid var(--color-border);
	}

	.details-actions .btn {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.5rem 1rem;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		color: var(--color-text-primary);
		border-radius: var(--radius-sm);
		font-size: 0.875rem;
	}

	.details-actions .btn:hover {
		background-color: var(--color-bg-hover);
	}

	.details-actions .btn-primary {
		background-color: var(--color-accent);
		border-color: var(--color-accent);
		color: white;
	}

	.details-actions .btn-primary:hover {
		background-color: var(--color-accent-hover);
	}
</style>
