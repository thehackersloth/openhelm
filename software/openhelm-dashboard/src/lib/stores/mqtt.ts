/**
 * MQTT WebSocket Store
 * Real-time messaging between OpenHelm nodes
 */

import { writable, derived } from 'svelte/store';

export interface MQTTMessage {
    topic: string;
    payload: any;
    timestamp: number;
}

export interface NodeStatus {
    hostname: string;
    online: boolean;
    lastSeen: number;
    cpuTemp?: number;
    cpuUsage?: number;
    memoryPercent?: number;
    diskPercent?: number;
    services?: Record<string, string>;
}

export interface AIDetection {
    camera: string;
    timestamp: number;
    detections: Array<{
        class_name: string;
        confidence: number;
        bbox: number[];
    }>;
}

export interface Alert {
    type: string;
    severity: 'info' | 'warning' | 'critical' | 'emergency';
    message: string;
    timestamp: number;
    data: any;
    acknowledged: boolean;
}

interface MQTTState {
    connected: boolean;
    connecting: boolean;
    error: string | null;
    nodes: Record<string, NodeStatus>;
    latestDetections: AIDetection | null;
    alerts: Alert[];
    messages: MQTTMessage[];
}

const initialState: MQTTState = {
    connected: false,
    connecting: false,
    error: null,
    nodes: {},
    latestDetections: null,
    alerts: [],
    messages: [],
};

function createMQTTStore() {
    const { subscribe, set, update } = writable<MQTTState>(initialState);

    let client: any = null;  // Paho MQTT client
    let serverUrl = '';
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;

    async function connect(url: string = 'ws://network.local:9001/mqtt') {
        serverUrl = url;
        update(s => ({ ...s, connecting: true, error: null }));

        try {
            // Dynamic import for Paho MQTT
            const Paho = await import('paho-mqtt');

            const clientId = `openhelm-dashboard-${Math.random().toString(16).slice(2)}`;
            const urlObj = new URL(url);

            client = new Paho.Client(urlObj.hostname, Number(urlObj.port) || 9001, clientId);

            client.onConnectionLost = (responseObject: any) => {
                console.log('MQTT disconnected:', responseObject.errorMessage);
                update(s => ({ ...s, connected: false }));

                // Reconnect
                if (reconnectTimeout) clearTimeout(reconnectTimeout);
                reconnectTimeout = setTimeout(() => connect(serverUrl), 5000);
            };

            client.onMessageArrived = (message: any) => {
                handleMessage(message.destinationName, message.payloadString);
            };

            await new Promise<void>((resolve, reject) => {
                client.connect({
                    onSuccess: () => {
                        console.log('MQTT connected');
                        update(s => ({ ...s, connected: true, connecting: false }));

                        // Subscribe to topics
                        client.subscribe('openhelm/#');

                        resolve();
                    },
                    onFailure: (err: any) => {
                        console.error('MQTT connection failed:', err);
                        update(s => ({ ...s, error: err.errorMessage, connecting: false }));
                        reject(err);
                    },
                    useSSL: url.startsWith('wss://'),
                });
            });
        } catch (error) {
            update(s => ({ ...s, error: String(error), connecting: false }));
        }
    }

    function handleMessage(topic: string, payload: string) {
        try {
            const data = JSON.parse(payload);
            const timestamp = Date.now();

            update(s => {
                const newState = { ...s };

                // Store message
                newState.messages = [
                    { topic, payload: data, timestamp },
                    ...s.messages.slice(0, 99),  // Keep last 100
                ];

                // Handle specific topics
                if (topic.startsWith('openhelm/status/')) {
                    const nodeName = topic.split('/')[2];
                    if (nodeName !== 'nodes') {
                        newState.nodes = {
                            ...s.nodes,
                            [nodeName]: {
                                hostname: nodeName,
                                online: true,
                                lastSeen: timestamp,
                                cpuTemp: data.cpu?.temperature,
                                cpuUsage: data.cpu?.usage_percent,
                                memoryPercent: data.memory?.percent,
                                diskPercent: data.disk?.percent,
                                services: data.services,
                            },
                        };
                    }
                }

                if (topic === 'openhelm/ai/detections') {
                    newState.latestDetections = data;
                }

                if (topic.startsWith('openhelm/alerts/')) {
                    const alert: Alert = {
                        type: data.type,
                        severity: data.severity,
                        message: data.message,
                        timestamp: data.timestamp * 1000,
                        data: data.data,
                        acknowledged: false,
                    };
                    newState.alerts = [alert, ...s.alerts.slice(0, 49)];
                }

                return newState;
            });
        } catch (e) {
            // Not JSON, ignore
        }
    }

    function publish(topic: string, payload: any, retain: boolean = false) {
        if (!client || !client.isConnected()) {
            console.error('MQTT not connected');
            return;
        }

        const message = new (client as any).Message(JSON.stringify(payload));
        message.destinationName = topic;
        message.retained = retain;
        client.send(message);
    }

    function acknowledgeAlert(index: number) {
        update(s => {
            const alerts = [...s.alerts];
            if (alerts[index]) {
                alerts[index] = { ...alerts[index], acknowledged: true };
            }
            return { ...s, alerts };
        });
    }

    function clearAlerts() {
        update(s => ({ ...s, alerts: [] }));
    }

    function disconnect() {
        if (reconnectTimeout) {
            clearTimeout(reconnectTimeout);
            reconnectTimeout = null;
        }
        if (client && client.isConnected()) {
            client.disconnect();
        }
        client = null;
        set(initialState);
    }

    return {
        subscribe,
        connect,
        disconnect,
        publish,
        acknowledgeAlert,
        clearAlerts,
    };
}

export const mqtt = createMQTTStore();

// Derived stores
export const activeAlerts = derived(
    mqtt,
    $mqtt => $mqtt.alerts.filter(a => !a.acknowledged)
);

export const criticalAlerts = derived(
    mqtt,
    $mqtt => $mqtt.alerts.filter(a =>
        !a.acknowledged &&
        (a.severity === 'critical' || a.severity === 'emergency')
    )
);

export const onlineNodes = derived(
    mqtt,
    $mqtt => {
        const now = Date.now();
        return Object.values($mqtt.nodes).filter(
            node => now - node.lastSeen < 30000  // 30 second timeout
        );
    }
);
