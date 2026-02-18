/**
 * @file opencpn_web_control_pi.h
 * @brief OpenCPN Web Control Plugin - Main Plugin Header
 *
 * This plugin provides a REST API and WebSocket interface for controlling
 * OpenCPN remotely. It embeds a lightweight HTTP server (cpp-httplib) that
 * exposes navigation data, routes, and waypoints via RESTful endpoints.
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#ifndef OPENCPN_WEB_CONTROL_PI_H
#define OPENCPN_WEB_CONTROL_PI_H

#include <memory>
#include <string>
#include <atomic>

// OpenCPN Plugin SDK
#include "ocpn_plugin.h"

// Forward declarations
class WebServer;
class ApiHandlers;

/**
 * @brief Plugin version information
 */
constexpr int PLUGIN_VERSION_MAJOR = 0;
constexpr int PLUGIN_VERSION_MINOR = 1;
constexpr int PLUGIN_VERSION_PATCH = 0;

/**
 * @brief Default configuration values
 */
namespace PluginDefaults {
    constexpr int HTTP_PORT = 8080;
    constexpr const char* BIND_ADDRESS = "0.0.0.0";
    constexpr bool ENABLE_WEBSOCKET = true;
    constexpr int WEBSOCKET_UPDATE_INTERVAL_MS = 1000;
}

/**
 * @brief Current navigation position data
 *
 * Thread-safe structure for storing the latest position fix
 * received from OpenCPN's NMEA stream.
 */
struct NavigationData {
    double latitude = 0.0;
    double longitude = 0.0;
    double course_over_ground = 0.0;  // degrees true
    double speed_over_ground = 0.0;   // knots
    double heading_magnetic = 0.0;    // degrees
    double heading_true = 0.0;        // degrees
    double variation = 0.0;           // degrees
    int satellites = 0;
    int fix_time = 0;                 // Unix timestamp
    bool valid = false;

    // Thread safety
    mutable std::atomic<bool> lock{false};

    void update(const PlugIn_Position_Fix_Ex& fix);
    NavigationData snapshot() const;
};

/**
 * @class opencpn_web_control_pi
 * @brief Main OpenCPN Web Control Plugin class
 *
 * Implements the OpenCPN plugin interface (API 1.18+) and manages
 * the embedded web server for remote control capabilities.
 *
 * Key features:
 * - REST API for navigation data (GET /api/v1/position)
 * - REST API for route management (GET/POST /api/v1/routes)
 * - REST API for waypoint management (GET/POST /api/v1/waypoints)
 * - WebSocket streaming for real-time updates
 */
class opencpn_web_control_pi : public opencpn_plugin_18 {
public:
    /**
     * @brief Construct plugin instance
     * @param ppimgr Pointer to OpenCPN's plugin manager
     */
    explicit opencpn_web_control_pi(void* ppimgr);

    /**
     * @brief Destructor - ensures clean shutdown
     */
    ~opencpn_web_control_pi() override;

    // Disable copy/move
    opencpn_web_control_pi(const opencpn_web_control_pi&) = delete;
    opencpn_web_control_pi& operator=(const opencpn_web_control_pi&) = delete;
    opencpn_web_control_pi(opencpn_web_control_pi&&) = delete;
    opencpn_web_control_pi& operator=(opencpn_web_control_pi&&) = delete;

    //-------------------------------------------------------------------------
    // OpenCPN Plugin API - Required Methods
    //-------------------------------------------------------------------------

    /**
     * @brief Initialize the plugin
     * @return Plugin capability flags
     */
    int Init() override;

    /**
     * @brief Deinitialize the plugin
     * @return true on successful shutdown
     */
    bool DeInit() override;

    /**
     * @brief Get plugin API major version
     */
    int GetAPIVersionMajor() override;

    /**
     * @brief Get plugin API minor version
     */
    int GetAPIVersionMinor() override;

    /**
     * @brief Get plugin major version
     */
    int GetPlugInVersionMajor() override;

    /**
     * @brief Get plugin minor version
     */
    int GetPlugInVersionMinor() override;

    /**
     * @brief Get plugin bitmap for UI
     */
    wxBitmap* GetPlugInBitmap() override;

    /**
     * @brief Get plugin common name
     */
    wxString GetCommonName() override;

    /**
     * @brief Get plugin short description
     */
    wxString GetShortDescription() override;

    /**
     * @brief Get plugin long description
     */
    wxString GetLongDescription() override;

    //-------------------------------------------------------------------------
    // OpenCPN Plugin API - Event Handlers
    //-------------------------------------------------------------------------

    /**
     * @brief Handle position fix updates from NMEA
     * @param pfix Position fix data
     */
    void SetPositionFixEx(PlugIn_Position_Fix_Ex& pfix);

    //-------------------------------------------------------------------------
    // Plugin-specific Methods
    //-------------------------------------------------------------------------

    /**
     * @brief Get current navigation data
     * @return Thread-safe copy of current position
     */
    NavigationData GetCurrentPosition() const;

    /**
     * @brief Check if web server is running
     */
    bool IsServerRunning() const;

    /**
     * @brief Get configured HTTP port
     */
    int GetHttpPort() const { return m_http_port; }

    /**
     * @brief Get server bind address
     */
    std::string GetBindAddress() const { return m_bind_address; }

private:
    /**
     * @brief Start the embedded web server
     * @return true on success
     */
    bool StartWebServer();

    /**
     * @brief Stop the embedded web server
     */
    void StopWebServer();

    /**
     * @brief Load plugin configuration
     */
    void LoadConfig();

    /**
     * @brief Save plugin configuration
     */
    void SaveConfig();

private:
    // Plugin manager reference
    void* m_plugin_manager;

    // Web server components
    std::unique_ptr<WebServer> m_web_server;
    std::unique_ptr<ApiHandlers> m_api_handlers;

    // Current navigation data
    NavigationData m_nav_data;

    // Configuration
    int m_http_port;
    std::string m_bind_address;
    bool m_websocket_enabled;
    int m_websocket_update_interval;

    // State
    std::atomic<bool> m_initialized{false};
    std::atomic<bool> m_server_running{false};
};

#endif // OPENCPN_WEB_CONTROL_PI_H
