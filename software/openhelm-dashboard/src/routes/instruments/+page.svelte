<script lang="ts">
    import { onMount, onDestroy } from 'svelte';
    import { signalK, speedKnots, headingDegrees, cogDegrees, depthFeet, windSpeedKnots, windAngleDegrees } from '$lib/stores/signalk';

    onMount(() => {
        signalK.connect();
    });

    onDestroy(() => {
        signalK.disconnect();
    });

    function formatNumber(value: number | null, decimals: number = 1): string {
        return value !== null ? value.toFixed(decimals) : '--';
    }

    function formatPosition(pos: { latitude: number; longitude: number } | null): string {
        if (!pos) return '-- --.---\' N  -- --.---\' W';

        const latDir = pos.latitude >= 0 ? 'N' : 'S';
        const lonDir = pos.longitude >= 0 ? 'E' : 'W';

        const lat = Math.abs(pos.latitude);
        const lon = Math.abs(pos.longitude);

        const latDeg = Math.floor(lat);
        const latMin = (lat - latDeg) * 60;

        const lonDeg = Math.floor(lon);
        const lonMin = (lon - lonDeg) * 60;

        return `${latDeg}° ${latMin.toFixed(3)}' ${latDir}  ${lonDeg}° ${lonMin.toFixed(3)}' ${lonDir}`;
    }
</script>

<svelte:head>
    <title>Instruments - OpenHelm</title>
</svelte:head>

<div class="instruments-page">
    <header>
        <h1>Instruments</h1>
        <div class="connection-status" class:connected={$signalK.connected}>
            {$signalK.connected ? '● Connected' : '○ Disconnected'}
        </div>
    </header>

    <div class="instruments-grid">
        <!-- Speed -->
        <div class="instrument-card large">
            <div class="instrument-label">Speed</div>
            <div class="instrument-value">{formatNumber($speedKnots)}</div>
            <div class="instrument-unit">kts</div>
        </div>

        <!-- Heading -->
        <div class="instrument-card large">
            <div class="instrument-label">Heading</div>
            <div class="instrument-value">{formatNumber($headingDegrees, 0)}°</div>
            <div class="instrument-unit">MAG</div>
        </div>

        <!-- COG -->
        <div class="instrument-card">
            <div class="instrument-label">COG</div>
            <div class="instrument-value">{formatNumber($cogDegrees, 0)}°</div>
        </div>

        <!-- Depth -->
        <div class="instrument-card">
            <div class="instrument-label">Depth</div>
            <div class="instrument-value">{formatNumber($depthFeet)}</div>
            <div class="instrument-unit">ft</div>
        </div>

        <!-- Wind Speed -->
        <div class="instrument-card">
            <div class="instrument-label">Wind Speed</div>
            <div class="instrument-value">{formatNumber($windSpeedKnots)}</div>
            <div class="instrument-unit">kts</div>
        </div>

        <!-- Wind Angle -->
        <div class="instrument-card">
            <div class="instrument-label">Wind Angle</div>
            <div class="instrument-value">{formatNumber($windAngleDegrees, 0)}°</div>
            <div class="instrument-unit">APP</div>
        </div>

        <!-- Position -->
        <div class="instrument-card wide">
            <div class="instrument-label">Position</div>
            <div class="instrument-value position">
                {formatPosition($signalK.vessel.navigation.position)}
            </div>
        </div>
    </div>

    <!-- Wind Rose -->
    <div class="wind-rose-container">
        <svg class="wind-rose" viewBox="0 0 200 200">
            <!-- Compass circle -->
            <circle cx="100" cy="100" r="90" fill="none" stroke="var(--border)" stroke-width="2"/>

            <!-- Cardinal markers -->
            <text x="100" y="20" text-anchor="middle" class="cardinal">N</text>
            <text x="180" y="105" text-anchor="middle" class="cardinal">E</text>
            <text x="100" y="190" text-anchor="middle" class="cardinal">S</text>
            <text x="20" y="105" text-anchor="middle" class="cardinal">W</text>

            <!-- Heading indicator -->
            {#if $headingDegrees !== null}
                <g transform="rotate({$headingDegrees}, 100, 100)">
                    <line x1="100" y1="100" x2="100" y2="25" stroke="var(--accent)" stroke-width="3"/>
                    <polygon points="100,15 95,30 105,30" fill="var(--accent)"/>
                </g>
            {/if}

            <!-- Wind arrow -->
            {#if $windAngleDegrees !== null}
                <g transform="rotate({$windAngleDegrees}, 100, 100)">
                    <line x1="100" y1="100" x2="100" y2="40" stroke="var(--success)" stroke-width="2"/>
                    <polygon points="100,30 93,50 107,50" fill="var(--success)"/>
                </g>
            {/if}

            <!-- Boat icon -->
            <polygon points="100,85 90,115 100,110 110,115" fill="var(--text)" opacity="0.8"/>
        </svg>
    </div>
</div>

<style>
    .instruments-page {
        padding: 1rem;
        max-width: 1200px;
        margin: 0 auto;
    }

    header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 1.5rem;
    }

    h1 {
        margin: 0;
        font-size: 1.5rem;
    }

    .connection-status {
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        font-size: 0.875rem;
        background: var(--surface);
        color: var(--text-secondary);
    }

    .connection-status.connected {
        color: var(--success);
    }

    .instruments-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 1rem;
        margin-bottom: 2rem;
    }

    .instrument-card {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 0.5rem;
        padding: 1rem;
        text-align: center;
    }

    .instrument-card.large {
        grid-column: span 2;
    }

    .instrument-card.wide {
        grid-column: 1 / -1;
    }

    .instrument-label {
        font-size: 0.75rem;
        color: var(--text-secondary);
        text-transform: uppercase;
        margin-bottom: 0.25rem;
    }

    .instrument-value {
        font-size: 2rem;
        font-weight: bold;
        font-family: 'SF Mono', Monaco, monospace;
    }

    .instrument-card.large .instrument-value {
        font-size: 3rem;
    }

    .instrument-value.position {
        font-size: 1rem;
    }

    .instrument-unit {
        font-size: 0.75rem;
        color: var(--text-secondary);
    }

    .wind-rose-container {
        display: flex;
        justify-content: center;
        padding: 1rem;
    }

    .wind-rose {
        width: 200px;
        height: 200px;
    }

    .cardinal {
        font-size: 14px;
        fill: var(--text);
        font-weight: bold;
    }

    @media (max-width: 600px) {
        .instruments-grid {
            grid-template-columns: repeat(2, 1fr);
        }

        .instrument-card.large {
            grid-column: span 2;
        }
    }
</style>
