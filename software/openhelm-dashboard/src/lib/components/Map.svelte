<script lang="ts">
	import { onMount, onDestroy, createEventDispatcher } from 'svelte';

	export let center: [number, number] = [0, 0];
	export let zoom: number = 10;
	export let markers: Array<{lat: number; lon: number; label?: string; icon?: string}> = [];
	export let tracks: Array<Array<{lat: number; lon: number}>> = [];
	export let showControls: boolean = true;

	let mapContainer: HTMLDivElement;
	let map: any = null;
	let L: any = null;
	let markerLayer: any = null;
	let trackLayer: any = null;

	const dispatch = createEventDispatcher();

	onMount(async () => {
		if (typeof window !== 'undefined') {
			const leaflet = await import('leaflet');
			L = leaflet.default;

			map = L.map(mapContainer, {
				center: center,
				zoom: zoom,
				zoomControl: showControls
			});

			// OpenStreetMap tiles (offline capable with tile server)
			L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
				attribution: '&copy; OpenStreetMap contributors',
				maxZoom: 19
			}).addTo(map);

			// Create layers for markers and tracks
			markerLayer = L.layerGroup().addTo(map);
			trackLayer = L.layerGroup().addTo(map);

			updateMarkers();
			updateTracks();

			map.on('click', (e: any) => {
				dispatch('click', { lat: e.latlng.lat, lon: e.latlng.lng });
			});

			map.on('moveend', () => {
				dispatch('move', {
					center: [map.getCenter().lat, map.getCenter().lng],
					zoom: map.getZoom()
				});
			});
		}
	});

	onDestroy(() => {
		if (map) {
			map.remove();
		}
	});

	function updateMarkers() {
		if (!markerLayer || !L) return;

		markerLayer.clearLayers();

		markers.forEach(marker => {
			const m = L.marker([marker.lat, marker.lon]);
			if (marker.label) {
				m.bindPopup(marker.label);
			}
			markerLayer.addLayer(m);
		});
	}

	function updateTracks() {
		if (!trackLayer || !L) return;

		trackLayer.clearLayers();

		tracks.forEach((track, i) => {
			const latlngs = track.map(p => [p.lat, p.lon]);
			const color = ['#ff0000', '#00ff00', '#0000ff', '#ffff00'][i % 4];
			L.polyline(latlngs, { color, weight: 3 }).addTo(trackLayer);
		});
	}

	$: if (map && center) {
		map.setView(center, zoom);
	}

	$: if (markerLayer) {
		updateMarkers();
	}

	$: if (trackLayer) {
		updateTracks();
	}

	export function flyTo(lat: number, lon: number, zoomLevel?: number) {
		if (map) {
			map.flyTo([lat, lon], zoomLevel ?? zoom);
		}
	}

	export function fitBounds(bounds: [[number, number], [number, number]]) {
		if (map) {
			map.fitBounds(bounds);
		}
	}
</script>

<div class="map-container" bind:this={mapContainer}></div>

<style>
	.map-container {
		width: 100%;
		height: 100%;
		min-height: 300px;
		background: #1a1a2e;
		border-radius: 0.5rem;
		overflow: hidden;
	}

	:global(.leaflet-container) {
		height: 100%;
		width: 100%;
		background: #1a1a2e;
	}

	:global(.leaflet-tile-pane) {
		filter: invert(1) hue-rotate(180deg) brightness(0.9) contrast(0.9);
	}

	:global(.leaflet-control-zoom) {
		border: none !important;
	}

	:global(.leaflet-control-zoom a) {
		background: #1a1a2e !important;
		color: white !important;
		border: 1px solid #333 !important;
	}
</style>
