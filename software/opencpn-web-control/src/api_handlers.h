/**
 * @file api_handlers.h
 * @brief REST API Endpoint Handlers
 *
 * Implements the REST API endpoints for the OpenCPN Web Control plugin.
 * Provides handlers for position, routes, and waypoints.
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#ifndef API_HANDLERS_H
#define API_HANDLERS_H

#include <string>
#include <vector>
#include <memory>

// Forward declarations
namespace httplib {
    struct Request;
    struct Response;
}

class WebServer;
class opencpn_web_control_pi;

/**
 * @brief Route data structure
 */
struct Route {
    std::string guid;           // Unique identifier
    std::string name;           // Route name
    std::string description;    // Optional description
    std::vector<std::string> waypoint_guids;  // Ordered list of waypoint GUIDs
    bool active = false;        // Currently navigating this route

    // Metadata
    double total_distance_nm = 0.0;
    int waypoint_count = 0;
};

/**
 * @brief Waypoint data structure
 */
struct Waypoint {
    std::string guid;           // Unique identifier
    std::string name;           // Waypoint name
    std::string description;    // Optional description
    double latitude = 0.0;
    double longitude = 0.0;
    std::string symbol;         // Icon/symbol name

    // Optional properties
    double arrival_radius_nm = 0.05;  // Arrival circle radius
    bool show_name = true;
};

/**
 * @class ApiHandlers
 * @brief REST API endpoint handlers for OpenCPN Web Control
 *
 * Implements the following API endpoints:
 *
 * Position:
 *   GET  /api/v1/position          - Get current position
 *   GET  /api/v1/position/history  - Get position history (if available)
 *
 * Routes:
 *   GET    /api/v1/routes          - List all routes
 *   GET    /api/v1/routes/:guid    - Get specific route
 *   POST   /api/v1/routes          - Create new route
 *   PUT    /api/v1/routes/:guid    - Update route
 *   DELETE /api/v1/routes/:guid    - Delete route
 *   POST   /api/v1/routes/:guid/activate - Activate route for navigation
 *
 * Waypoints:
 *   GET    /api/v1/waypoints       - List all waypoints
 *   GET    /api/v1/waypoints/:guid - Get specific waypoint
 *   POST   /api/v1/waypoints       - Create new waypoint
 *   PUT    /api/v1/waypoints/:guid - Update waypoint
 *   DELETE /api/v1/waypoints/:guid - Delete waypoint
 *
 * System:
 *   GET  /api/v1/status            - Plugin and server status
 *   GET  /api/v1/config            - Get configuration
 *   PUT  /api/v1/config            - Update configuration
 */
class ApiHandlers {
public:
    /**
     * @brief Construct API handlers
     * @param plugin Reference to the main plugin instance
     */
    explicit ApiHandlers(opencpn_web_control_pi& plugin);

    /**
     * @brief Destructor
     */
    ~ApiHandlers();

    /**
     * @brief Register all API endpoints with the web server
     * @param server Web server instance
     */
    void RegisterEndpoints(WebServer& server);

private:
    //-------------------------------------------------------------------------
    // Position Endpoints
    //-------------------------------------------------------------------------

    /**
     * @brief GET /api/v1/position - Get current position
     */
    void HandleGetPosition(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief GET /api/v1/position/history - Get position history
     */
    void HandleGetPositionHistory(const httplib::Request& req, httplib::Response& res);

    //-------------------------------------------------------------------------
    // Route Endpoints
    //-------------------------------------------------------------------------

    /**
     * @brief GET /api/v1/routes - List all routes
     */
    void HandleListRoutes(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief GET /api/v1/routes/:guid - Get specific route
     */
    void HandleGetRoute(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief POST /api/v1/routes - Create new route
     */
    void HandleCreateRoute(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief PUT /api/v1/routes/:guid - Update route
     */
    void HandleUpdateRoute(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief DELETE /api/v1/routes/:guid - Delete route
     */
    void HandleDeleteRoute(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief POST /api/v1/routes/:guid/activate - Activate route
     */
    void HandleActivateRoute(const httplib::Request& req, httplib::Response& res);

    //-------------------------------------------------------------------------
    // Waypoint Endpoints
    //-------------------------------------------------------------------------

    /**
     * @brief GET /api/v1/waypoints - List all waypoints
     */
    void HandleListWaypoints(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief GET /api/v1/waypoints/:guid - Get specific waypoint
     */
    void HandleGetWaypoint(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief POST /api/v1/waypoints - Create new waypoint
     */
    void HandleCreateWaypoint(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief PUT /api/v1/waypoints/:guid - Update waypoint
     */
    void HandleUpdateWaypoint(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief DELETE /api/v1/waypoints/:guid - Delete waypoint
     */
    void HandleDeleteWaypoint(const httplib::Request& req, httplib::Response& res);

    //-------------------------------------------------------------------------
    // System Endpoints
    //-------------------------------------------------------------------------

    /**
     * @brief GET /api/v1/status - Plugin status
     */
    void HandleGetStatus(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief GET /api/v1/config - Get configuration
     */
    void HandleGetConfig(const httplib::Request& req, httplib::Response& res);

    /**
     * @brief PUT /api/v1/config - Update configuration
     */
    void HandleUpdateConfig(const httplib::Request& req, httplib::Response& res);

    //-------------------------------------------------------------------------
    // Utility Methods
    //-------------------------------------------------------------------------

    /**
     * @brief Send JSON success response
     */
    void SendJsonResponse(httplib::Response& res, const std::string& json, int status = 200);

    /**
     * @brief Send JSON error response
     */
    void SendErrorResponse(httplib::Response& res, const std::string& message, int status = 400);

    /**
     * @brief Extract path parameter from request
     */
    std::string GetPathParam(const httplib::Request& req, const std::string& name);

private:
    // Reference to main plugin
    opencpn_web_control_pi& m_plugin;

    // Cached data (in full implementation, would query OpenCPN directly)
    std::vector<Route> m_routes;
    std::vector<Waypoint> m_waypoints;
};

#endif // API_HANDLERS_H
