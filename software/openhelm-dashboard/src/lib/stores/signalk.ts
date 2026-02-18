/**
 * Signal K WebSocket Store
 * Real-time marine data from Signal K server
 */

import { writable, derived, type Readable } from 'svelte/store';

export interface Position {
    latitude: number;
    longitude: number;
}

export interface NavigationData {
    position: Position | null;
    speedOverGround: number | null;  // m/s
    courseOverGroundTrue: number | null;  // radians
    headingMagnetic: number | null;  // radians
    headingTrue: number | null;  // radians
}

export interface EnvironmentData {
    depth: number | null;  // meters
    windSpeedApparent: number | null;  // m/s
    windAngleApparent: number | null;  // radians
    windSpeedTrue: number | null;  // m/s
    windAngleTrueWater: number | null;  // radians
    waterTemperature: number | null;  // Kelvin
}

export interface VesselData {
    name: string | null;
    mmsi: string | null;
    navigation: NavigationData;
    environment: EnvironmentData;
}

interface SignalKState {
    connected: boolean;
    connecting: boolean;
    error: string | null;
    vessel: VesselData;
    lastUpdate: number;
}

const initialState: SignalKState = {
    connected: false,
    connecting: false,
    error: null,
    vessel: {
        name: null,
        mmsi: null,
        navigation: {
            position: null,
            speedOverGround: null,
            courseOverGroundTrue: null,
            headingMagnetic: null,
            headingTrue: null,
        },
        environment: {
            depth: null,
            windSpeedApparent: null,
            windAngleApparent: null,
            windSpeedTrue: null,
            windAngleTrueWater: null,
            waterTemperature: null,
        },
    },
    lastUpdate: 0,
};

function createSignalKStore() {
    const { subscribe, set, update } = writable<SignalKState>(initialState);

    let ws: WebSocket | null = null;
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
    let serverUrl = '';

    function connect(url: string = 'ws://navigation.local:3000/signalk/v1/stream?subscribe=all') {
        serverUrl = url;

        update(s => ({ ...s, connecting: true, error: null }));

        try {
            ws = new WebSocket(url);

            ws.onopen = () => {
                console.log('Signal K connected');
                update(s => ({ ...s, connected: true, connecting: false, error: null }));
            };

            ws.onclose = (event) => {
                console.log('Signal K disconnected:', event.code);
                update(s => ({ ...s, connected: false, connecting: false }));

                // Reconnect after delay
                if (reconnectTimeout) clearTimeout(reconnectTimeout);
                reconnectTimeout = setTimeout(() => connect(serverUrl), 5000);
            };

            ws.onerror = (error) => {
                console.error('Signal K error:', error);
                update(s => ({ ...s, error: 'WebSocket error', connecting: false }));
            };

            ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    handleMessage(data);
                } catch (e) {
                    console.error('Failed to parse Signal K message:', e);
                }
            };
        } catch (error) {
            update(s => ({ ...s, error: String(error), connecting: false }));
        }
    }

    function handleMessage(data: any) {
        if (data.updates) {
            for (const updateItem of data.updates) {
                if (updateItem.values) {
                    for (const value of updateItem.values) {
                        updateValue(value.path, value.value);
                    }
                }
            }
        }
    }

    function updateValue(path: string, value: any) {
        update(s => {
            const newState = { ...s, lastUpdate: Date.now() };

            switch (path) {
                // Navigation
                case 'navigation.position':
                    newState.vessel.navigation.position = value;
                    break;
                case 'navigation.speedOverGround':
                    newState.vessel.navigation.speedOverGround = value;
                    break;
                case 'navigation.courseOverGroundTrue':
                    newState.vessel.navigation.courseOverGroundTrue = value;
                    break;
                case 'navigation.headingMagnetic':
                    newState.vessel.navigation.headingMagnetic = value;
                    break;
                case 'navigation.headingTrue':
                    newState.vessel.navigation.headingTrue = value;
                    break;

                // Environment
                case 'environment.depth.belowTransducer':
                case 'environment.depth.belowKeel':
                    newState.vessel.environment.depth = value;
                    break;
                case 'environment.wind.speedApparent':
                    newState.vessel.environment.windSpeedApparent = value;
                    break;
                case 'environment.wind.angleApparent':
                    newState.vessel.environment.windAngleApparent = value;
                    break;
                case 'environment.wind.speedTrue':
                    newState.vessel.environment.windSpeedTrue = value;
                    break;
                case 'environment.wind.angleTrueWater':
                    newState.vessel.environment.windAngleTrueWater = value;
                    break;
                case 'environment.water.temperature':
                    newState.vessel.environment.waterTemperature = value;
                    break;

                // Vessel info
                case 'name':
                    newState.vessel.name = value;
                    break;
                case 'mmsi':
                    newState.vessel.mmsi = value;
                    break;
            }

            return newState;
        });
    }

    function disconnect() {
        if (reconnectTimeout) {
            clearTimeout(reconnectTimeout);
            reconnectTimeout = null;
        }
        if (ws) {
            ws.close();
            ws = null;
        }
        set(initialState);
    }

    return {
        subscribe,
        connect,
        disconnect,
    };
}

export const signalK = createSignalKStore();

// Derived stores for common conversions
export const speedKnots: Readable<number | null> = derived(
    signalK,
    $sk => $sk.vessel.navigation.speedOverGround !== null
        ? $sk.vessel.navigation.speedOverGround * 1.94384  // m/s to knots
        : null
);

export const headingDegrees: Readable<number | null> = derived(
    signalK,
    $sk => {
        const heading = $sk.vessel.navigation.headingMagnetic ?? $sk.vessel.navigation.headingTrue;
        return heading !== null ? (heading * 180 / Math.PI) % 360 : null;
    }
);

export const cogDegrees: Readable<number | null> = derived(
    signalK,
    $sk => $sk.vessel.navigation.courseOverGroundTrue !== null
        ? ($sk.vessel.navigation.courseOverGroundTrue * 180 / Math.PI) % 360
        : null
);

export const depthFeet: Readable<number | null> = derived(
    signalK,
    $sk => $sk.vessel.environment.depth !== null
        ? $sk.vessel.environment.depth * 3.28084  // meters to feet
        : null
);

export const windSpeedKnots: Readable<number | null> = derived(
    signalK,
    $sk => $sk.vessel.environment.windSpeedApparent !== null
        ? $sk.vessel.environment.windSpeedApparent * 1.94384
        : null
);

export const windAngleDegrees: Readable<number | null> = derived(
    signalK,
    $sk => $sk.vessel.environment.windAngleApparent !== null
        ? $sk.vessel.environment.windAngleApparent * 180 / Math.PI
        : null
);
