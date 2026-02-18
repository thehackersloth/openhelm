/**
 * @file web_server.h
 * @brief HTTP Server Wrapper using cpp-httplib
 *
 * Provides an abstraction over cpp-httplib for the embedded web server,
 * including REST endpoint registration and WebSocket support.
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#ifndef WEB_SERVER_H
#define WEB_SERVER_H

#include <string>
#include <functional>
#include <memory>
#include <thread>
#include <atomic>
#include <mutex>
#include <vector>

// Forward declare cpp-httplib types to avoid header pollution
namespace httplib {
    class Server;
    struct Request;
    struct Response;
}

// Forward declarations
struct NavigationData;

/**
 * @brief HTTP request handler function type
 */
using RequestHandler = std::function<void(const httplib::Request&, httplib::Response&)>;

/**
 * @brief WebSocket connection handle
 */
struct WebSocketConnection {
    int id;
    std::atomic<bool> connected{true};
    // In real implementation, would hold socket reference
};

/**
 * @class WebServer
 * @brief Embedded HTTP server wrapper
 *
 * Wraps cpp-httplib to provide:
 * - REST endpoint registration
 * - Static file serving
 * - WebSocket upgrade and messaging
 * - Thread-safe operation
 */
class WebServer {
public:
    /**
     * @brief Construct web server
     * @param bind_address IP address to bind (e.g., "0.0.0.0")
     * @param port TCP port number
     */
    WebServer(const std::string& bind_address, int port);

    /**
     * @brief Destructor - ensures clean shutdown
     */
    ~WebServer();

    // Disable copy/move
    WebServer(const WebServer&) = delete;
    WebServer& operator=(const WebServer&) = delete;
    WebServer(WebServer&&) = delete;
    WebServer& operator=(WebServer&&) = delete;

    //-------------------------------------------------------------------------
    // Server Lifecycle
    //-------------------------------------------------------------------------

    /**
     * @brief Start the server in a background thread
     * @return true if server started successfully
     */
    bool Start();

    /**
     * @brief Stop the server gracefully
     */
    void Stop();

    /**
     * @brief Check if server is running
     */
    bool IsRunning() const { return m_running.load(); }

    /**
     * @brief Get the port server is listening on
     */
    int GetPort() const { return m_port; }

    /**
     * @brief Get the bind address
     */
    std::string GetBindAddress() const { return m_bind_address; }

    //-------------------------------------------------------------------------
    // REST Endpoint Registration
    //-------------------------------------------------------------------------

    /**
     * @brief Register a GET endpoint
     * @param path URL path (e.g., "/api/v1/position")
     * @param handler Request handler function
     */
    void Get(const std::string& path, RequestHandler handler);

    /**
     * @brief Register a POST endpoint
     * @param path URL path
     * @param handler Request handler function
     */
    void Post(const std::string& path, RequestHandler handler);

    /**
     * @brief Register a PUT endpoint
     * @param path URL path
     * @param handler Request handler function
     */
    void Put(const std::string& path, RequestHandler handler);

    /**
     * @brief Register a DELETE endpoint
     * @param path URL path
     * @param handler Request handler function
     */
    void Delete(const std::string& path, RequestHandler handler);

    /**
     * @brief Set directory for static file serving
     * @param mount_point URL path prefix (e.g., "/")
     * @param dir Local directory path
     */
    void SetMountPoint(const std::string& mount_point, const std::string& dir);

    //-------------------------------------------------------------------------
    // WebSocket Support
    //-------------------------------------------------------------------------

    /**
     * @brief Broadcast position update to all WebSocket clients
     * @param nav_data Current navigation data
     */
    void BroadcastPositionUpdate(const NavigationData& nav_data);

    /**
     * @brief Broadcast message to all WebSocket clients
     * @param message JSON message string
     */
    void BroadcastMessage(const std::string& message);

    /**
     * @brief Get number of connected WebSocket clients
     */
    size_t GetWebSocketClientCount() const;

private:
    /**
     * @brief Server thread main function
     */
    void ServerThread();

    /**
     * @brief Setup default CORS headers
     */
    void SetupCorsHeaders();

    /**
     * @brief Setup WebSocket upgrade handler
     */
    void SetupWebSocketHandler();

private:
    // Server configuration
    std::string m_bind_address;
    int m_port;

    // cpp-httplib server instance
    std::unique_ptr<httplib::Server> m_server;

    // Server thread
    std::thread m_server_thread;
    std::atomic<bool> m_running{false};
    std::atomic<bool> m_should_stop{false};

    // WebSocket connections
    mutable std::mutex m_ws_mutex;
    std::vector<std::shared_ptr<WebSocketConnection>> m_ws_connections;
    int m_next_ws_id{0};
};

#endif // WEB_SERVER_H
