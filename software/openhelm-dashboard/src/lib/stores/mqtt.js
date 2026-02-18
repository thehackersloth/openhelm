/**
 * MQTT Connection Store for OpenHelm Dashboard
 *
 * Manages WebSocket connection to MQTT broker for real-time data updates.
 * Provides subscription management and message parsing.
 */

import { writable, derived } from 'svelte/store';
import { browser } from '$app/environment';

// Connection configuration
const defaultConfig = {
	host: 'localhost',
	port: 9001, // WebSocket port
	path: '/mqtt',
	clientId: `openhelm-dashboard-${Math.random().toString(16).substr(2, 8)}`,
	reconnectInterval: 5000,
	keepalive: 60
};

// Connection state
export const connectionState = writable('disconnected');
export const lastError = writable(null);
export const isConnected = derived(connectionState, ($state) => $state === 'connected');

// Message stores for different topics
export const navigationData = writable({});
export const systemData = writable({});
export const sensorData = writable({});

// Internal state
let client = null;
let reconnectTimer = null;
let subscriptions = new Map();

/**
 * Initialize MQTT connection
 * @param {Object} config - Connection configuration
 */
export async function connect(config = {}) {
	if (!browser) return;

	const mergedConfig = { ...defaultConfig, ...config };

	connectionState.set('connecting');
	lastError.set(null);

	try {
		// Dynamic import for browser-only MQTT client
		const mqtt = await import('mqtt');

		const url = `ws://${mergedConfig.host}:${mergedConfig.port}${mergedConfig.path}`;

		client = mqtt.connect(url, {
			clientId: mergedConfig.clientId,
			keepalive: mergedConfig.keepalive,
			reconnectPeriod: mergedConfig.reconnectInterval,
			clean: true
		});

		client.on('connect', () => {
			connectionState.set('connected');
			lastError.set(null);
			console.log('MQTT connected');

			// Resubscribe to all topics
			subscriptions.forEach((callback, topic) => {
				client.subscribe(topic, { qos: 1 });
			});
		});

		client.on('message', (topic, message) => {
			handleMessage(topic, message);
		});

		client.on('error', (err) => {
			console.error('MQTT error:', err);
			lastError.set(err.message);
		});

		client.on('close', () => {
			connectionState.set('disconnected');
		});

		client.on('reconnect', () => {
			connectionState.set('reconnecting');
		});

	} catch (err) {
		console.error('Failed to initialize MQTT:', err);
		lastError.set(err.message);
		connectionState.set('error');

		// Schedule reconnection attempt
		scheduleReconnect(mergedConfig);
	}
}

/**
 * Disconnect from MQTT broker
 */
export function disconnect() {
	if (reconnectTimer) {
		clearTimeout(reconnectTimer);
		reconnectTimer = null;
	}

	if (client) {
		client.end(true);
		client = null;
	}

	connectionState.set('disconnected');
}

/**
 * Subscribe to an MQTT topic
 * @param {string} topic - Topic to subscribe to
 * @param {Function} callback - Callback for messages
 */
export function subscribe(topic, callback) {
	subscriptions.set(topic, callback);

	if (client && client.connected) {
		client.subscribe(topic, { qos: 1 }, (err) => {
			if (err) {
				console.error(`Failed to subscribe to ${topic}:`, err);
			}
		});
	}

	// Return unsubscribe function
	return () => {
		subscriptions.delete(topic);
		if (client && client.connected) {
			client.unsubscribe(topic);
		}
	};
}

/**
 * Publish a message to an MQTT topic
 * @param {string} topic - Topic to publish to
 * @param {any} payload - Message payload
 * @param {Object} options - Publish options
 */
export function publish(topic, payload, options = {}) {
	if (!client || !client.connected) {
		console.warn('Cannot publish: MQTT not connected');
		return false;
	}

	const message = typeof payload === 'object' ? JSON.stringify(payload) : String(payload);

	client.publish(topic, message, {
		qos: options.qos || 1,
		retain: options.retain || false
	});

	return true;
}

/**
 * Handle incoming MQTT messages
 * @param {string} topic - Message topic
 * @param {Buffer} message - Message payload
 */
function handleMessage(topic, message) {
	try {
		const payload = JSON.parse(message.toString());

		// Route message to appropriate store based on topic
		if (topic.startsWith('openhelm/nav/')) {
			navigationData.update((data) => ({
				...data,
				[topic]: payload,
				_lastUpdate: Date.now()
			}));
		} else if (topic.startsWith('openhelm/system/')) {
			systemData.update((data) => ({
				...data,
				[topic]: payload,
				_lastUpdate: Date.now()
			}));
		} else if (topic.startsWith('openhelm/sensors/')) {
			sensorData.update((data) => ({
				...data,
				[topic]: payload,
				_lastUpdate: Date.now()
			}));
		}

		// Call specific subscription callback if exists
		const callback = subscriptions.get(topic);
		if (callback) {
			callback(payload, topic);
		}

		// Handle wildcard subscriptions
		subscriptions.forEach((cb, pattern) => {
			if (pattern.includes('#') || pattern.includes('+')) {
				if (topicMatches(pattern, topic)) {
					cb(payload, topic);
				}
			}
		});

	} catch (err) {
		console.warn('Failed to parse MQTT message:', err);
	}
}

/**
 * Check if a topic matches a pattern
 * @param {string} pattern - Topic pattern with wildcards
 * @param {string} topic - Actual topic
 */
function topicMatches(pattern, topic) {
	const patternParts = pattern.split('/');
	const topicParts = topic.split('/');

	for (let i = 0; i < patternParts.length; i++) {
		if (patternParts[i] === '#') {
			return true;
		}
		if (patternParts[i] !== '+' && patternParts[i] !== topicParts[i]) {
			return false;
		}
	}

	return patternParts.length === topicParts.length;
}

/**
 * Schedule a reconnection attempt
 * @param {Object} config - Connection configuration
 */
function scheduleReconnect(config) {
	if (reconnectTimer) {
		clearTimeout(reconnectTimer);
	}

	reconnectTimer = setTimeout(() => {
		connect(config);
	}, config.reconnectInterval);
}

// OpenHelm specific topic helpers
export const topics = {
	// Navigation data
	position: 'openhelm/nav/position',
	heading: 'openhelm/nav/heading',
	speed: 'openhelm/nav/speed',
	depth: 'openhelm/nav/depth',
	wind: 'openhelm/nav/wind',

	// Autopilot
	autopilotState: 'openhelm/autopilot/state',
	autopilotCommand: 'openhelm/autopilot/command',

	// System
	nodeStatus: 'openhelm/system/+/status',
	nodeMetrics: 'openhelm/system/+/metrics',

	// Sensors
	temperature: 'openhelm/sensors/temperature/+',
	voltage: 'openhelm/sensors/voltage/+',

	// Cameras
	cameraStatus: 'openhelm/cameras/+/status'
};

/**
 * Send autopilot command
 * @param {string} command - Command type
 * @param {any} value - Command value
 */
export function sendAutopilotCommand(command, value) {
	return publish(topics.autopilotCommand, {
		command,
		value,
		timestamp: Date.now()
	});
}

/**
 * Request node restart
 * @param {string} nodeId - Node identifier
 */
export function requestNodeRestart(nodeId) {
	return publish(`openhelm/system/${nodeId}/command`, {
		action: 'restart',
		timestamp: Date.now()
	});
}

// Export store interface
export const mqttStore = {
	connect,
	disconnect,
	subscribe,
	publish,
	connectionState,
	isConnected,
	lastError,
	navigationData,
	systemData,
	sensorData,
	topics,
	sendAutopilotCommand,
	requestNodeRestart
};

export default mqttStore;
