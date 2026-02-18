/**
 * @file api_handlers.cpp
 * @brief REST API Endpoint Handlers Implementation
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#include "api_handlers.h"
#include "web_server.h"
#include "opencpn_web_control_pi.h"

#include <httplib.h>
#include <nlohmann/json.hpp>

#include <iostream>
#include <chrono>
#include <iomanip>
#include <sstream>

using json = nlohmann::json;

//-----------------------------------------------------------------------------
// ApiHandlers Implementation
//-----------------------------------------------------------------------------

ApiHandlers::ApiHandlers(opencpn_web_control_pi& plugin)
    : m_plugin(plugin)
{
    // Initialize with some sample data for testing
    // In production, this would be populated from OpenCPN
}

ApiHandlers::~ApiHandlers() = default;

void ApiHandlers::RegisterEndpoints(WebServer& server) {
    // API root - returns API info
    server.Get("/api/v1", [this](const httplib::Request& req, httplib::Response& res) {
        json response = {
            {"name", "OpenCPN Web Control API"},
            {"version", "1.0.0"},
            {"endpoints", {
                {"position", "/api/v1/position"},
                {"routes", "/api/v1/routes"},
                {"waypoints", "/api/v1/waypoints"},
                {"status", "/api/v1/status"},
                {"stream", "/api/v1/events"}
            }}
        };
        SendJsonResponse(res, response.dump(2));
    });

    // Position endpoints
    server.Get("/api/v1/position", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetPosition(req, res);
    });

    server.Get("/api/v1/position/history", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetPositionHistory(req, res);
    });

    // Route endpoints
    server.Get("/api/v1/routes", [this](const httplib::Request& req, httplib::Response& res) {
        HandleListRoutes(req, res);
    });

    server.Get(R"(/api/v1/routes/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetRoute(req, res);
    });

    server.Post("/api/v1/routes", [this](const httplib::Request& req, httplib::Response& res) {
        HandleCreateRoute(req, res);
    });

    server.Put(R"(/api/v1/routes/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleUpdateRoute(req, res);
    });

    server.Delete(R"(/api/v1/routes/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleDeleteRoute(req, res);
    });

    server.Post(R"(/api/v1/routes/([a-zA-Z0-9\-]+)/activate)", [this](const httplib::Request& req, httplib::Response& res) {
        HandleActivateRoute(req, res);
    });

    // Waypoint endpoints
    server.Get("/api/v1/waypoints", [this](const httplib::Request& req, httplib::Response& res) {
        HandleListWaypoints(req, res);
    });

    server.Get(R"(/api/v1/waypoints/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetWaypoint(req, res);
    });

    server.Post("/api/v1/waypoints", [this](const httplib::Request& req, httplib::Response& res) {
        HandleCreateWaypoint(req, res);
    });

    server.Put(R"(/api/v1/waypoints/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleUpdateWaypoint(req, res);
    });

    server.Delete(R"(/api/v1/waypoints/([a-zA-Z0-9\-]+))", [this](const httplib::Request& req, httplib::Response& res) {
        HandleDeleteWaypoint(req, res);
    });

    // System endpoints
    server.Get("/api/v1/status", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetStatus(req, res);
    });

    server.Get("/api/v1/config", [this](const httplib::Request& req, httplib::Response& res) {
        HandleGetConfig(req, res);
    });

    server.Put("/api/v1/config", [this](const httplib::Request& req, httplib::Response& res) {
        HandleUpdateConfig(req, res);
    });

    std::cout << "[ApiHandlers] Registered all API endpoints" << std::endl;
}

//-----------------------------------------------------------------------------
// Position Endpoints
//-----------------------------------------------------------------------------

void ApiHandlers::HandleGetPosition(const httplib::Request& req, httplib::Response& res) {
    auto nav_data = m_plugin.GetCurrentPosition();

    json response = {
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
    };

    SendJsonResponse(res, response.dump(2));
}

void ApiHandlers::HandleGetPositionHistory(const httplib::Request& req, httplib::Response& res) {
    // TODO: Implement position history tracking
    // For now, return empty array

    json response = {
        {"history", json::array()},
        {"message", "Position history not yet implemented"}
    };

    SendJsonResponse(res, response.dump(2));
}

//-----------------------------------------------------------------------------
// Route Endpoints
//-----------------------------------------------------------------------------

void ApiHandlers::HandleListRoutes(const httplib::Request& req, httplib::Response& res) {
    // TODO: Query routes from OpenCPN
    // For now, return stub data

    json routes = json::array();

    for (const auto& route : m_routes) {
        routes.push_back({
            {"guid", route.guid},
            {"name", route.name},
            {"description", route.description},
            {"waypoint_count", route.waypoint_count},
            {"total_distance_nm", route.total_distance_nm},
            {"active", route.active}
        });
    }

    json response = {
        {"routes", routes},
        {"count", m_routes.size()}
    };

    SendJsonResponse(res, response.dump(2));
}

void ApiHandlers::HandleGetRoute(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    // TODO: Query specific route from OpenCPN
    // For now, search in local cache

    for (const auto& route : m_routes) {
        if (route.guid == guid) {
            json response = {
                {"guid", route.guid},
                {"name", route.name},
                {"description", route.description},
                {"waypoints", route.waypoint_guids},
                {"total_distance_nm", route.total_distance_nm},
                {"active", route.active}
            };
            SendJsonResponse(res, response.dump(2));
            return;
        }
    }

    SendErrorResponse(res, "Route not found", 404);
}

void ApiHandlers::HandleCreateRoute(const httplib::Request& req, httplib::Response& res) {
    try {
        auto body = json::parse(req.body);

        Route route;
        route.guid = "route-" + std::to_string(std::chrono::system_clock::now().time_since_epoch().count());
        route.name = body.value("name", "Unnamed Route");
        route.description = body.value("description", "");

        if (body.contains("waypoints") && body["waypoints"].is_array()) {
            for (const auto& wp : body["waypoints"]) {
                route.waypoint_guids.push_back(wp.get<std::string>());
            }
        }

        route.waypoint_count = route.waypoint_guids.size();

        // TODO: Send route to OpenCPN
        m_routes.push_back(route);

        json response = {
            {"guid", route.guid},
            {"name", route.name},
            {"message", "Route created successfully"}
        };

        SendJsonResponse(res, response.dump(2), 201);

    } catch (const json::exception& e) {
        SendErrorResponse(res, std::string("Invalid JSON: ") + e.what(), 400);
    }
}

void ApiHandlers::HandleUpdateRoute(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    // TODO: Update route in OpenCPN
    SendErrorResponse(res, "Route update not yet implemented", 501);
}

void ApiHandlers::HandleDeleteRoute(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    // TODO: Delete route from OpenCPN
    auto it = std::remove_if(m_routes.begin(), m_routes.end(),
        [&guid](const Route& r) { return r.guid == guid; });

    if (it != m_routes.end()) {
        m_routes.erase(it, m_routes.end());
        json response = {{"message", "Route deleted"}};
        SendJsonResponse(res, response.dump(2));
    } else {
        SendErrorResponse(res, "Route not found", 404);
    }
}

void ApiHandlers::HandleActivateRoute(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    // TODO: Activate route in OpenCPN navigation
    // For now, just mark as active in local cache

    for (auto& route : m_routes) {
        route.active = (route.guid == guid);
    }

    json response = {
        {"message", "Route activation not yet fully implemented"},
        {"guid", guid}
    };

    SendJsonResponse(res, response.dump(2));
}

//-----------------------------------------------------------------------------
// Waypoint Endpoints
//-----------------------------------------------------------------------------

void ApiHandlers::HandleListWaypoints(const httplib::Request& req, httplib::Response& res) {
    // TODO: Query waypoints from OpenCPN

    json waypoints = json::array();

    for (const auto& wp : m_waypoints) {
        waypoints.push_back({
            {"guid", wp.guid},
            {"name", wp.name},
            {"latitude", wp.latitude},
            {"longitude", wp.longitude},
            {"symbol", wp.symbol},
            {"description", wp.description}
        });
    }

    json response = {
        {"waypoints", waypoints},
        {"count", m_waypoints.size()}
    };

    SendJsonResponse(res, response.dump(2));
}

void ApiHandlers::HandleGetWaypoint(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    for (const auto& wp : m_waypoints) {
        if (wp.guid == guid) {
            json response = {
                {"guid", wp.guid},
                {"name", wp.name},
                {"latitude", wp.latitude},
                {"longitude", wp.longitude},
                {"symbol", wp.symbol},
                {"description", wp.description},
                {"arrival_radius_nm", wp.arrival_radius_nm},
                {"show_name", wp.show_name}
            };
            SendJsonResponse(res, response.dump(2));
            return;
        }
    }

    SendErrorResponse(res, "Waypoint not found", 404);
}

void ApiHandlers::HandleCreateWaypoint(const httplib::Request& req, httplib::Response& res) {
    try {
        auto body = json::parse(req.body);

        Waypoint wp;
        wp.guid = "waypoint-" + std::to_string(std::chrono::system_clock::now().time_since_epoch().count());
        wp.name = body.value("name", "Unnamed Waypoint");
        wp.latitude = body.value("latitude", 0.0);
        wp.longitude = body.value("longitude", 0.0);
        wp.symbol = body.value("symbol", "diamond");
        wp.description = body.value("description", "");
        wp.arrival_radius_nm = body.value("arrival_radius_nm", 0.05);
        wp.show_name = body.value("show_name", true);

        // TODO: Send waypoint to OpenCPN
        m_waypoints.push_back(wp);

        json response = {
            {"guid", wp.guid},
            {"name", wp.name},
            {"latitude", wp.latitude},
            {"longitude", wp.longitude},
            {"message", "Waypoint created successfully"}
        };

        SendJsonResponse(res, response.dump(2), 201);

    } catch (const json::exception& e) {
        SendErrorResponse(res, std::string("Invalid JSON: ") + e.what(), 400);
    }
}

void ApiHandlers::HandleUpdateWaypoint(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    // TODO: Update waypoint in OpenCPN
    SendErrorResponse(res, "Waypoint update not yet implemented", 501);
}

void ApiHandlers::HandleDeleteWaypoint(const httplib::Request& req, httplib::Response& res) {
    std::string guid = GetPathParam(req, "guid");

    auto it = std::remove_if(m_waypoints.begin(), m_waypoints.end(),
        [&guid](const Waypoint& wp) { return wp.guid == guid; });

    if (it != m_waypoints.end()) {
        m_waypoints.erase(it, m_waypoints.end());
        json response = {{"message", "Waypoint deleted"}};
        SendJsonResponse(res, response.dump(2));
    } else {
        SendErrorResponse(res, "Waypoint not found", 404);
    }
}

//-----------------------------------------------------------------------------
// System Endpoints
//-----------------------------------------------------------------------------

void ApiHandlers::HandleGetStatus(const httplib::Request& req, httplib::Response& res) {
    auto now = std::chrono::system_clock::now();
    auto time = std::chrono::system_clock::to_time_t(now);

    json response = {
        {"plugin", {
            {"name", "OpenCPN Web Control"},
            {"version", std::to_string(PLUGIN_VERSION_MAJOR) + "." +
                        std::to_string(PLUGIN_VERSION_MINOR) + "." +
                        std::to_string(PLUGIN_VERSION_PATCH)},
            {"api_version", "1.0.0"}
        }},
        {"server", {
            {"running", m_plugin.IsServerRunning()},
            {"port", m_plugin.GetHttpPort()},
            {"bind_address", m_plugin.GetBindAddress()}
        }},
        {"position", {
            {"valid", m_plugin.GetCurrentPosition().valid}
        }},
        {"data", {
            {"routes_count", m_routes.size()},
            {"waypoints_count", m_waypoints.size()}
        }},
        {"timestamp", time}
    };

    SendJsonResponse(res, response.dump(2));
}

void ApiHandlers::HandleGetConfig(const httplib::Request& req, httplib::Response& res) {
    json response = {
        {"http_port", m_plugin.GetHttpPort()},
        {"bind_address", m_plugin.GetBindAddress()},
        {"websocket_enabled", true},
        {"update_interval_ms", 1000}
    };

    SendJsonResponse(res, response.dump(2));
}

void ApiHandlers::HandleUpdateConfig(const httplib::Request& req, httplib::Response& res) {
    // TODO: Implement configuration update
    // Would require restart of server for port changes

    SendErrorResponse(res, "Configuration update not yet implemented", 501);
}

//-----------------------------------------------------------------------------
// Utility Methods
//-----------------------------------------------------------------------------

void ApiHandlers::SendJsonResponse(httplib::Response& res, const std::string& json_str, int status) {
    res.status = status;
    res.set_content(json_str, "application/json");
}

void ApiHandlers::SendErrorResponse(httplib::Response& res, const std::string& message, int status) {
    json error = {
        {"error", true},
        {"message", message},
        {"status", status}
    };
    res.status = status;
    res.set_content(error.dump(2), "application/json");
}

std::string ApiHandlers::GetPathParam(const httplib::Request& req, const std::string& name) {
    // cpp-httplib stores path matches in req.matches
    // matches[0] is the full path, matches[1] is the first capture group
    if (req.matches.size() > 1) {
        return req.matches[1].str();
    }
    return "";
}
