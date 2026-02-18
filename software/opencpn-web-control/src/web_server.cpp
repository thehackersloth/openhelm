/**
 * @file web_server.cpp
 * @brief HTTP Server Implementation using cpp-httplib
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#include "web_server.h"
#include "opencpn_web_control_pi.h"

// Include cpp-httplib
#define CPPHTTPLIB_THREAD_POOL_COUNT 4
#include <httplib.h>

#include <nlohmann/json.hpp>
#include <iostream>
#include <chrono>

using json = nlohmann::json;

//-----------------------------------------------------------------------------
// WebServer Implementation
//-----------------------------------------------------------------------------

WebServer::WebServer(const std::string& bind_address, int port)
    : m_bind_address(bind_address)
    , m_port(port)
    , m_server(std::make_unique<httplib::Server>())
{
    // Configure server defaults
    m_server->set_read_timeout(5, 0);   // 5 seconds
    m_server->set_write_timeout(5, 0);  // 5 seconds
    m_server->set_keep_alive_max_count(100);

    // Setup CORS for browser access
    SetupCorsHeaders();

    // Setup WebSocket upgrade handler
    SetupWebSocketHandler();
}

WebServer::~WebServer() {
    Stop();
}

bool WebServer::Start() {
    if (m_running.load()) {
        return true;  // Already running
    }

    m_should_stop.store(false);

    // Start server in background thread
    m_server_thread = std::thread(&WebServer::ServerThread, this);

    // Wait a moment for server to start
    std::this_thread::sleep_for(std::chrono::milliseconds(100));

    // Check if server started successfully
    if (m_running.load()) {
        std::cout << "[WebServer] Started on " << m_bind_address
                  << ":" << m_port << std::endl;
        return true;
    }

    return false;
}

void WebServer::Stop() {
    if (!m_running.load()) {
        return;
    }

    std::cout << "[WebServer] Stopping..." << std::endl;

    m_should_stop.store(true);

    // Signal server to stop
    if (m_server) {
        m_server->stop();
    }

    // Wait for thread to finish
    if (m_server_thread.joinable()) {
        m_server_thread.join();
    }

    // Close all WebSocket connections
    {
        std::lock_guard<std::mutex> lock(m_ws_mutex);
        for (auto& conn : m_ws_connections) {
            conn->connected.store(false);
        }
        m_ws_connections.clear();
    }

    m_running.store(false);
    std::cout << "[WebServer] Stopped" << std::endl;
}

void WebServer::ServerThread() {
    m_running.store(true);

    // Block and listen for connections
    if (!m_server->listen(m_bind_address.c_str(), m_port)) {
        std::cerr << "[WebServer] Failed to listen on " << m_bind_address
                  << ":" << m_port << std::endl;
        m_running.store(false);
        return;
    }

    m_running.store(false);
}

//-----------------------------------------------------------------------------
// REST Endpoint Registration
//-----------------------------------------------------------------------------

void WebServer::Get(const std::string& path, RequestHandler handler) {
    m_server->Get(path.c_str(), [handler](const httplib::Request& req,
                                          httplib::Response& res) {
        handler(req, res);
    });
}

void WebServer::Post(const std::string& path, RequestHandler handler) {
    m_server->Post(path.c_str(), [handler](const httplib::Request& req,
                                           httplib::Response& res) {
        handler(req, res);
    });
}

void WebServer::Put(const std::string& path, RequestHandler handler) {
    m_server->Put(path.c_str(), [handler](const httplib::Request& req,
                                          httplib::Response& res) {
        handler(req, res);
    });
}

void WebServer::Delete(const std::string& path, RequestHandler handler) {
    m_server->Delete(path.c_str(), [handler](const httplib::Request& req,
                                             httplib::Response& res) {
        handler(req, res);
    });
}

void WebServer::SetMountPoint(const std::string& mount_point, const std::string& dir) {
    m_server->set_mount_point(mount_point.c_str(), dir.c_str());
}

//-----------------------------------------------------------------------------
// CORS Configuration
//-----------------------------------------------------------------------------

void WebServer::SetupCorsHeaders() {
    // Pre-flight OPTIONS handler for CORS
    m_server->Options(".*", [](const httplib::Request& req, httplib::Response& res) {
        res.set_header("Access-Control-Allow-Origin", "*");
        res.set_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS");
        res.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization");
        res.set_header("Access-Control-Max-Age", "86400");
        res.status = 204;
    });

    // Add CORS headers to all responses
    m_server->set_post_routing_handler([](const httplib::Request& req,
                                          httplib::Response& res) {
        res.set_header("Access-Control-Allow-Origin", "*");
    });
}

//-----------------------------------------------------------------------------
// WebSocket Support
//-----------------------------------------------------------------------------

void WebServer::SetupWebSocketHandler() {
    // WebSocket upgrade endpoint
    // Note: cpp-httplib doesn't have native WebSocket support.
    // For a full implementation, consider using:
    // - uWebSockets (https://github.com/uNetworking/uWebSockets)
    // - websocketpp (https://github.com/zaphoyd/websocketpp)
    // - Boost.Beast WebSocket
    //
    // This is a placeholder that returns SSE (Server-Sent Events) as fallback

    m_server->Get("/api/v1/stream", [this](const httplib::Request& req,
                                            httplib::Response& res) {
        // Check for WebSocket upgrade request
        auto upgrade = req.get_header_value("Upgrade");
        if (upgrade == "websocket") {
            // WebSocket not directly supported by cpp-httplib
            // Return 501 Not Implemented with fallback instructions
            res.status = 501;
            res.set_content(
                R"({"error": "WebSocket not supported. Use SSE endpoint /api/v1/events instead."})",
                "application/json"
            );
            return;
        }

        // Return info about streaming options
        json response = {
            {"websocket", false},
            {"sse_endpoint", "/api/v1/events"},
            {"message", "Use SSE for real-time updates"}
        };
        res.set_content(response.dump(), "application/json");
    });

    // Server-Sent Events (SSE) endpoint as WebSocket alternative
    // This provides real-time streaming that works in browsers
    m_server->Get("/api/v1/events", [this](const httplib::Request& req,
                                            httplib::Response& res) {
        res.set_header("Content-Type", "text/event-stream");
        res.set_header("Cache-Control", "no-cache");
        res.set_header("Connection", "keep-alive");

        // Create a connection tracker
        auto conn = std::make_shared<WebSocketConnection>();
        conn->id = m_next_ws_id++;

        {
            std::lock_guard<std::mutex> lock(m_ws_mutex);
            m_ws_connections.push_back(conn);
        }

        // SSE content provider
        res.set_content_provider(
            "text/event-stream",
            [this, conn](size_t offset, httplib::DataSink& sink) {
                // Keep connection open and send periodic updates
                // The actual data sending happens via BroadcastPositionUpdate

                // Send keepalive comment every 15 seconds
                static auto last_keepalive = std::chrono::steady_clock::now();
                auto now = std::chrono::steady_clock::now();

                if (now - last_keepalive > std::chrono::seconds(15)) {
                    sink.write(": keepalive\n\n", 13);
                    last_keepalive = now;
                }

                // Return false to close connection if disconnected
                return conn->connected.load();
            }
        );
    });
}

void WebServer::BroadcastPositionUpdate(const NavigationData& nav_data) {
    json message = {
        {"type", "position"},
        {"data", {
            {"latitude", nav_data.latitude},
            {"longitude", nav_data.longitude},
            {"cog", nav_data.course_over_ground},
            {"sog", nav_data.speed_over_ground},
            {"hdm", nav_data.heading_magnetic},
            {"hdt", nav_data.heading_true},
            {"variation", nav_data.variation},
            {"satellites", nav_data.satellites},
            {"timestamp", nav_data.fix_time},
            {"valid", nav_data.valid}
        }}
    };

    BroadcastMessage(message.dump());
}

void WebServer::BroadcastMessage(const std::string& message) {
    // In a full WebSocket implementation, this would send to all connected clients
    // With SSE, the content provider would queue this message

    // For now, log the broadcast (useful for debugging)
    // std::cout << "[WebServer] Broadcasting: " << message << std::endl;

    // TODO: Implement proper message queue for SSE connections
    // Each SSE connection would need to poll this queue in its content provider
}

size_t WebServer::GetWebSocketClientCount() const {
    std::lock_guard<std::mutex> lock(m_ws_mutex);
    return m_ws_connections.size();
}
