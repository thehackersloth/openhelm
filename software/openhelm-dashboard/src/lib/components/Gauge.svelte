<!--
	Gauge Component for OpenHelm Dashboard

	A versatile circular gauge for displaying navigation instruments.
	Supports both standard value gauges and compass displays.
-->

<script>
	export let value = 0;
	export let max = 100;
	export let min = 0;
	export let unit = '';
	export let label = '';
	export let isCompass = false;
	export let decimals = 1;
	export let size = 'medium'; // small, medium, large
	export let showTicks = true;
	export let dangerZone = null; // { start: number, end: number }
	export let warningZone = null; // { start: number, end: number }

	// Calculate normalized value for arc
	$: normalizedValue = Math.max(min, Math.min(max, value));
	$: percentage = ((normalizedValue - min) / (max - min)) * 100;

	// Arc parameters
	const radius = 45;
	const strokeWidth = 8;
	const circumference = 2 * Math.PI * radius;

	// For standard gauge, use 270 degree arc
	$: arcLength = isCompass ? circumference : (circumference * 0.75);
	$: dashOffset = isCompass ? 0 : (arcLength * (1 - percentage / 100));

	// Compass cardinal directions
	const cardinals = ['N', 'E', 'S', 'W'];

	// Generate tick marks
	$: ticks = isCompass
		? Array.from({ length: 36 }, (_, i) => i * 10)
		: Array.from({ length: 11 }, (_, i) => min + ((max - min) / 10) * i);

	// Format display value
	$: displayValue = isCompass
		? Math.round(normalizedValue)
		: normalizedValue.toFixed(decimals);

	// Get color based on zones
	function getValueColor() {
		if (dangerZone && normalizedValue >= dangerZone.start && normalizedValue <= dangerZone.end) {
			return 'var(--color-danger)';
		}
		if (warningZone && normalizedValue >= warningZone.start && normalizedValue <= warningZone.end) {
			return 'var(--color-warning)';
		}
		return 'var(--color-accent)';
	}

	$: valueColor = getValueColor();
</script>

<div class="gauge gauge-{size}">
	<svg viewBox="0 0 100 100" class="gauge-svg">
		<!-- Background track -->
		<circle
			cx="50"
			cy="50"
			r={radius}
			fill="none"
			stroke="var(--color-bg-secondary)"
			stroke-width={strokeWidth}
			stroke-linecap="round"
			transform={isCompass ? '' : 'rotate(135 50 50)'}
			stroke-dasharray={isCompass ? 'none' : `${arcLength} ${circumference}`}
		/>

		{#if !isCompass}
			<!-- Value arc -->
			<circle
				cx="50"
				cy="50"
				r={radius}
				fill="none"
				stroke={valueColor}
				stroke-width={strokeWidth}
				stroke-linecap="round"
				transform="rotate(135 50 50)"
				stroke-dasharray="{arcLength} {circumference}"
				stroke-dashoffset={dashOffset}
				class="value-arc"
			/>
		{/if}

		{#if showTicks}
			<!-- Tick marks -->
			{#each ticks as tick, i}
				{@const angle = isCompass
					? tick
					: 135 + (i / (ticks.length - 1)) * 270}
				{@const isMajor = isCompass
					? tick % 30 === 0
					: i % 2 === 0}
				<line
					x1="50"
					y1={isMajor ? 8 : 10}
					x2="50"
					y2={isMajor ? 15 : 13}
					stroke={isMajor ? 'var(--color-text-secondary)' : 'var(--color-text-muted)'}
					stroke-width={isMajor ? 1.5 : 1}
					transform="rotate({angle} 50 50)"
				/>
			{/each}
		{/if}

		{#if isCompass}
			<!-- Cardinal directions -->
			{#each cardinals as cardinal, i}
				{@const angle = i * 90}
				<text
					x="50"
					y="22"
					text-anchor="middle"
					class="cardinal-text"
					transform="rotate({angle} 50 50) rotate({-angle} 50 22)"
				>
					{cardinal}
				</text>
			{/each}

			<!-- Compass needle -->
			<g transform="rotate({normalizedValue} 50 50)">
				<polygon
					points="50,18 47,50 50,45 53,50"
					fill="var(--color-accent)"
					class="compass-needle north"
				/>
				<polygon
					points="50,82 47,50 50,55 53,50"
					fill="var(--color-text-muted)"
					class="compass-needle south"
				/>
			</g>

			<!-- Lubber line (top reference mark) -->
			<line
				x1="50"
				y1="3"
				x2="50"
				y2="12"
				stroke="var(--color-warning)"
				stroke-width="3"
				stroke-linecap="round"
			/>
		{:else}
			<!-- Value pointer -->
			{@const pointerAngle = 135 + (percentage / 100) * 270}
			<line
				x1="50"
				y1="50"
				x2="50"
				y2="20"
				stroke={valueColor}
				stroke-width="2"
				stroke-linecap="round"
				transform="rotate({pointerAngle} 50 50)"
				class="pointer"
			/>

			<!-- Center dot -->
			<circle
				cx="50"
				cy="50"
				r="4"
				fill={valueColor}
			/>
		{/if}

		<!-- Center text -->
		<text x="50" y={isCompass ? 58 : 55} text-anchor="middle" class="value-text">
			{displayValue}
		</text>
		<text x="50" y={isCompass ? 68 : 67} text-anchor="middle" class="unit-text">
			{unit}
		</text>
	</svg>

	{#if label}
		<div class="gauge-label">{label}</div>
	{/if}
</div>

<style>
	.gauge {
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.gauge-small {
		width: 80px;
	}

	.gauge-medium {
		width: 120px;
	}

	.gauge-large {
		width: 180px;
	}

	.gauge-svg {
		width: 100%;
		height: auto;
	}

	.value-arc {
		transition: stroke-dashoffset 0.3s ease;
	}

	.pointer {
		transition: transform 0.3s ease;
	}

	.compass-needle {
		filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.3));
	}

	.value-text {
		font-family: var(--font-mono);
		font-size: 14px;
		font-weight: 700;
		fill: var(--color-text-primary);
	}

	.unit-text {
		font-size: 8px;
		fill: var(--color-text-secondary);
		text-transform: uppercase;
	}

	.cardinal-text {
		font-size: 8px;
		font-weight: 600;
		fill: var(--color-text-secondary);
	}

	.gauge-label {
		margin-top: 0.25rem;
		font-size: 0.75rem;
		font-weight: 500;
		color: var(--color-text-muted);
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	/* Size-specific text adjustments */
	.gauge-small .value-text {
		font-size: 12px;
	}

	.gauge-small .unit-text {
		font-size: 6px;
	}

	.gauge-large .value-text {
		font-size: 18px;
	}

	.gauge-large .unit-text {
		font-size: 10px;
	}
</style>
