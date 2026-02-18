/**
 * Signal K Data Store for OpenHelm Dashboard
 *
 * Manages WebSocket connection to Signal K server and provides
 * reactive stores for navigation data.
 */

import { writable, derived, readable } from 'svelte/store';
import { browser } from '$app/environment';

// Connection configuration
const defaultConfig = {
	host: 'localhost',
	port: 3000,
	path: '/signalk/v1/stream',
	reconnectInterval: 5000,
	subscribeAll: true
};

// Connection state
export const connectionState = writable('disconnected');
export const lastError = writable(null);
export const isConnected = derived(connectionState, ($state) => $state === 'connected');
export const serverInfo = writable(null);

// Navigation data stores
export const position = writable({ lat: null, lon: null, timestamp: null });
export const heading = writable({ magnetic: null, true: null, timestamp: null });
export const speed = writable({ sog: null, stw: null, timestamp: null });
export const depth = writable({ below: null, surface: null, timestamp: null });
export const wind = writable({ speed: null, angle: null, reference: 'apparent', timestamp: null });
export const courseOverGround = writable({ value: null, timestamp: null });
export const rudderAngle = writable({ value: null, timestamp: null });
export const waterTemperature = writable({ value: null, timestamp: null });
export const outsideTemperature = writable({ value: null, timestamp: null });
export const humidity = writable({ value: null, timestamp: null });
export const pressure = writable({ value: null, timestamp: null });

// Autopilot state
export const autopilot = writable({
	state: 'standby',
	mode: null,
	targetHeading: null,
	crossTrackError: null,
	timestamp: null
});

// AIS targets
export const aisTargets = writable(new Map());

// Internal state
let ws = null;
let reconnectTimer = null;
let pingTimer = null;
let config = { ...defaultConfig };

/**
 * Initialize Signal K connection
 * @param {Object} options - Connection options
 */
export async function connect(options = {}) {
	if (!browser) return;

	config = { ...defaultConfig, ...options };

	connectionState.set('connecting');
	lastError.set(null);

	try {
		const url = `ws://${config.host}:${config.port}${config.path}?subscribe=all`;

		ws = new WebSocket(url);

		ws.onopen = () => {
			connectionState.set('connected');
			lastError.set(null);
			console.log('Signal K connected');

			// Start ping timer
			startPingTimer();

			// Request server info
			sendMessage({
				context: 'vessels.self',
				requestId: 'server-info',
				get: [{ path: '' }]
			});
		};

		ws.onmessage = (event) => {
			handleMessage(event.data);
		};

		ws.onerror = (event) => {
			console.error('Signal K WebSocket error:', event);
			lastError.set('WebSocket error');
		};

		ws.onclose = (event) => {
			connectionState.set('disconnected');
			stopPingTimer();

			if (!event.wasClean) {
				scheduleReconnect();
			}
		};

	} catch (err) {
		console.error('Failed to connect to Signal K:', err);
		lastError.set(err.message);
		connectionState.set('error');
		scheduleReconnect();
	}
}

/**
 * Disconnect from Signal K server
 */
export function disconnect() {
	if (reconnectTimer) {
		clearTimeout(reconnectTimer);
		reconnectTimer = null;
	}

	stopPingTimer();

	if (ws) {
		ws.close(1000, 'Client disconnect');
		ws = null;
	}

	connectionState.set('disconnected');
}

/**
 * Send a message to Signal K server
 * @param {Object} message - Message object
 */
export function sendMessage(message) {
	if (ws && ws.readyState === WebSocket.OPEN) {
		ws.send(JSON.stringify(message));
		return true;
	}
	return false;
}

/**
 * Handle incoming Signal K messages
 * @param {string} data - Raw message data
 */
function handleMessage(data) {
	try {
		const message = JSON.parse(data);

		// Handle different message types
		if (message.updates) {
			handleUpdates(message.updates);
		}

		if (message.name) {
			// Server hello message
			serverInfo.set({
				name: message.name,
				version: message.version,
				self: message.self
			});
		}

	} catch (err) {
		console.warn('Failed to parse Signal K message:', err);
	}
}

/**
 * Process Signal K delta updates
 * @param {Array} updates - Array of update objects
 */
function handleUpdates(updates) {
	for (const update of updates) {
		const timestamp = update.timestamp ? new Date(update.timestamp) : new Date();

		if (!update.values) continue;

		for (const value of update.values) {
			updateStore(value.path, value.value, timestamp);
		}

		// Handle AIS targets
		if (update.context && update.context.startsWith('vessels.urn:mrn:imo:mmsi:')) {
			updateAISTarget(update);
		}
	}
}

/**
 * Update appropriate store based on path
 * @param {string} path - Signal K path
 * @param {any} value - New value
 * @param {Date} timestamp - Update timestamp
 */
function updateStore(path, value, timestamp) {
	switch (path) {
		case 'navigation.position':
			position.set({
				lat: value.latitude,
				lon: value.longitude,
				timestamp
			});
			break;

		case 'navigation.headingMagnetic':
			heading.update((h) => ({
				...h,
				magnetic: radToDeg(value),
				timestamp
			}));
			break;

		case 'navigation.headingTrue':
			heading.update((h) => ({
				...h,
				true: radToDeg(value),
				timestamp
			}));
			break;

		case 'navigation.speedOverGround':
			speed.update((s) => ({
				...s,
				sog: msToKnots(value),
				timestamp
			}));
			break;

		case 'navigation.speedThroughWater':
			speed.update((s) => ({
				...s,
				stw: msToKnots(value),
				timestamp
			}));
			break;

		case 'navigation.courseOverGroundTrue':
			courseOverGround.set({
				value: radToDeg(value),
				timestamp
			});
			break;

		case 'environment.depth.belowTransducer':
			depth.update((d) => ({
				...d,
				below: value,
				timestamp
			}));
			break;

		case 'environment.depth.belowSurface':
			depth.update((d) => ({
				...d,
				surface: value,
				timestamp
			}));
			break;

		case 'environment.wind.speedApparent':
			wind.update((w) => ({
				...w,
				speed: msToKnots(value),
				reference: 'apparent',
				timestamp
			}));
			break;

		case 'environment.wind.angleApparent':
			wind.update((w) => ({
				...w,
				angle: radToDeg(value),
				timestamp
			}));
			break;

		case 'environment.wind.speedTrue':
			wind.update((w) => ({
				...w,
				speed: msToKnots(value),
				reference: 'true',
				timestamp
			}));
			break;

		case 'environment.water.temperature':
			waterTemperature.set({
				value: kelvinToCelsius(value),
				timestamp
			});
			break;

		case 'environment.outside.temperature':
			outsideTemperature.set({
				value: kelvinToCelsius(value),
				timestamp
			});
			break;

		case 'environment.outside.humidity':
			humidity.set({
				value: value * 100,
				timestamp
			});
			break;

		case 'environment.outside.pressure':
			pressure.set({
				value: value / 100, // Pa to hPa
				timestamp
			});
			break;

		case 'steering.rudderAngle':
			rudderAngle.set({
				value: radToDeg(value),
				timestamp
			});
			break;

		case 'steering.autopilot.state':
			autopilot.update((ap) => ({
				...ap,
				state: value,
				timestamp
			}));
			break;

		case 'steering.autopilot.target.headingMagnetic':
			autopilot.update((ap) => ({
				...ap,
				targetHeading: radToDeg(value),
				timestamp
			}));
			break;
	}
}

/**
 * Update AIS target data
 * @param {Object} update - Update object with vessel context
 */
function updateAISTarget(update) {
	const mmsi = update.context.replace('vessels.urn:mrn:imo:mmsi:', '');

	aisTargets.update((targets) => {
		const existing = targets.get(mmsi) || {};
		const updated = { ...existing, mmsi, lastUpdate: new Date() };

		for (const value of update.values || []) {
			switch (value.path) {
				case 'name':
					updated.name = value.value;
					break;
				case 'navigation.position':
					updated.lat = value.value.latitude;
					updated.lon = value.value.longitude;
					break;
				case 'navigation.speedOverGround':
					updated.sog = msToKnots(value.value);
					break;
				case 'navigation.courseOverGroundTrue':
					updated.cog = radToDeg(value.value);
					break;
				case 'navigation.headingTrue':
					updated.heading = radToDeg(value.value);
					break;
				case 'design.length':
					updated.length = value.value.overall;
					break;
				case 'design.beam':
					updated.beam = value.value;
					break;
				case 'design.aisShipType':
					updated.shipType = value.value.id;
					break;
			}
		}

		targets.set(mmsi, updated);
		return new Map(targets);
	});
}

// Unit conversion helpers
function radToDeg(rad) {
	return rad * (180 / Math.PI);
}

function msToKnots(ms) {
	return ms * 1.94384;
}

function kelvinToCelsius(k) {
	return k - 273.15;
}

/**
 * Schedule reconnection attempt
 */
function scheduleReconnect() {
	if (reconnectTimer) {
		clearTimeout(reconnectTimer);
	}

	reconnectTimer = setTimeout(() => {
		connect(config);
	}, config.reconnectInterval);
}

/**
 * Start ping timer to keep connection alive
 */
function startPingTimer() {
	pingTimer = setInterval(() => {
		if (ws && ws.readyState === WebSocket.OPEN) {
			// Signal K doesn't require pings, but we can send a subscription refresh
		}
	}, 30000);
}

/**
 * Stop ping timer
 */
function stopPingTimer() {
	if (pingTimer) {
		clearInterval(pingTimer);
		pingTimer = null;
	}
}

// Derived stores for common use cases
export const positionFormatted = derived(position, ($pos) => {
	if ($pos.lat === null || $pos.lon === null) return null;

	const formatCoord = (value, type) => {
		const abs = Math.abs(value);
		const deg = Math.floor(abs);
		const min = ((abs - deg) * 60).toFixed(3);
		const dir = type === 'lat'
			? (value >= 0 ? 'N' : 'S')
			: (value >= 0 ? 'E' : 'W');
		return `${deg}° ${min}' ${dir}`;
	};

	return {
		lat: formatCoord($pos.lat, 'lat'),
		lon: formatCoord($pos.lon, 'lon')
	};
});

export const speedFormatted = derived(speed, ($speed) => ({
	sog: $speed.sog !== null ? $speed.sog.toFixed(1) : '--',
	stw: $speed.stw !== null ? $speed.stw.toFixed(1) : '--'
}));

export const depthFormatted = derived(depth, ($depth) => ({
	below: $depth.below !== null ? $depth.below.toFixed(1) : '--',
	surface: $depth.surface !== null ? $depth.surface.toFixed(1) : '--'
}));

// Derived convenience stores
export const signalK = {
	connect,
	disconnect,
	sendMessage
};

export const speedKnots = derived(speed, ($speed) => $speed.sog);
export const headingDegrees = derived(heading, ($heading) => $heading.magnetic ?? $heading.true);
export const cogDegrees = derived(courseOverGround, ($cog) => $cog.value);
export const depthFeet = derived(depth, ($depth) => $depth.below !== null ? $depth.below * 3.28084 : null);
export const windSpeedKnots = derived(wind, ($wind) => $wind.speed);
export const windAngleDegrees = derived(wind, ($wind) => $wind.angle);

// Export store interface
export const signalkStore = {
	connect,
	disconnect,
	sendMessage,
	connectionState,
	isConnected,
	lastError,
	serverInfo,
	position,
	positionFormatted,
	heading,
	speed,
	speedFormatted,
	depth,
	depthFormatted,
	wind,
	courseOverGround,
	rudderAngle,
	waterTemperature,
	outsideTemperature,
	humidity,
	pressure,
	autopilot,
	aisTargets
};

export default signalkStore;
