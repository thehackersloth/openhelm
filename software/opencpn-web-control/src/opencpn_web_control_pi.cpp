/**
 * @file opencpn_web_control_pi.cpp
 * @brief OpenCPN Web Control Plugin - Main Implementation
 *
 * @author OpenHelm Project
 * @license GPLv2+
 */

#include "opencpn_web_control_pi.h"
#include "web_server.h"
#include "api_handlers.h"

#include <cstring>
#include <iostream>

// Platform-specific export macros
#ifndef DECL_EXP
    #if defined(_WIN32) || defined(__CYGWIN__)
        #define DECL_EXP __declspec(dllexport)
    #elif defined(__GNUC__) && __GNUC__ >= 4
        #define DECL_EXP __attribute__((visibility("default")))
    #else
        #define DECL_EXP
    #endif
#endif

//-----------------------------------------------------------------------------
// NavigationData Implementation
//-----------------------------------------------------------------------------

void NavigationData::update(const PlugIn_Position_Fix_Ex& fix) {
    // Simple spinlock for thread safety
    bool expected = false;
    while (!lock.compare_exchange_weak(expected, true)) {
        expected = false;
    }

    latitude = fix.Lat;
    longitude = fix.Lon;
    course_over_ground = fix.Cog;
    speed_over_ground = fix.Sog;
    heading_magnetic = fix.Hdm;
    heading_true = fix.Hdt;
    variation = fix.Var;
    satellites = fix.nSats;
    fix_time = fix.FixTime;
    valid = true;

    lock.store(false);
}

NavigationData NavigationData::snapshot() const {
    // Simple spinlock for thread safety
    bool expected = false;
    while (!lock.compare_exchange_weak(expected, true)) {
        expected = false;
    }

    NavigationData copy;
    copy.latitude = latitude;
    copy.longitude = longitude;
    copy.course_over_ground = course_over_ground;
    copy.speed_over_ground = speed_over_ground;
    copy.heading_magnetic = heading_magnetic;
    copy.heading_true = heading_true;
    copy.variation = variation;
    copy.satellites = satellites;
    copy.fix_time = fix_time;
    copy.valid = valid;

    const_cast<std::atomic<bool>&>(lock).store(false);

    return copy;
}

//-----------------------------------------------------------------------------
// Plugin Entry Points (Required by OpenCPN)
//-----------------------------------------------------------------------------

extern "C" DECL_EXP opencpn_plugin* create_pi(void* ppimgr) {
    return new opencpn_web_control_pi(ppimgr);
}

extern "C" DECL_EXP void destroy_pi(opencpn_plugin* p) {
    delete p;
}

//-----------------------------------------------------------------------------
// opencpn_web_control_pi Implementation
//-----------------------------------------------------------------------------

opencpn_web_control_pi::opencpn_web_control_pi(void* ppimgr)
    : opencpn_plugin_18(ppimgr)
    , m_plugin_manager(ppimgr)
    , m_http_port(PluginDefaults::HTTP_PORT)
    , m_bind_address(PluginDefaults::BIND_ADDRESS)
    , m_websocket_enabled(PluginDefaults::ENABLE_WEBSOCKET)
    , m_websocket_update_interval(PluginDefaults::WEBSOCKET_UPDATE_INTERVAL_MS)
{
    // Constructor - minimal work, real init in Init()
}

opencpn_web_control_pi::~opencpn_web_control_pi() {
    // Ensure clean shutdown
    if (m_initialized.load()) {
        DeInit();
    }
}

//-----------------------------------------------------------------------------
// OpenCPN Plugin API Implementation
//-----------------------------------------------------------------------------

int opencpn_web_control_pi::Init() {
    // Load configuration from OpenCPN config file
    LoadConfig();

    // Create API handlers (needs reference to plugin for data access)
    m_api_handlers = std::make_unique<ApiHandlers>(*this);

    // Create and configure web server
    m_web_server = std::make_unique<WebServer>(m_bind_address, m_http_port);

    // Register API endpoints
    m_api_handlers->RegisterEndpoints(*m_web_server);

    // Start the web server
    if (!StartWebServer()) {
        std::cerr << "[WebControl] Failed to start web server on port "
                  << m_http_port << std::endl;
        // Continue anyway - plugin can still receive NMEA data
    }

    m_initialized.store(true);

    std::cout << "[WebControl] Plugin initialized, server on port "
              << m_http_port << std::endl;

    // Return capability flags
    // WANTS_NMEA_SENTENCES - We want NMEA data for position updates
    // WANTS_CONFIG - We have configurable settings
    return WANTS_NMEA_SENTENCES | WANTS_CONFIG;
}

bool opencpn_web_control_pi::DeInit() {
    std::cout << "[WebControl] Plugin shutting down..." << std::endl;

    // Stop web server first
    StopWebServer();

    // Clean up handlers
    m_api_handlers.reset();
    m_web_server.reset();

    // Save configuration
    SaveConfig();

    m_initialized.store(false);

    return true;
}

int opencpn_web_control_pi::GetAPIVersionMajor() {
    return OCPN_API_VERSION_MAJOR;
}

int opencpn_web_control_pi::GetAPIVersionMinor() {
    return OCPN_API_VERSION_MINOR;
}

int opencpn_web_control_pi::GetPlugInVersionMajor() {
    return PLUGIN_VERSION_MAJOR;
}

int opencpn_web_control_pi::GetPlugInVersionMinor() {
    return PLUGIN_VERSION_MINOR;
}

wxBitmap* opencpn_web_control_pi::GetPlugInBitmap() {
    // TODO: Return actual plugin icon bitmap
    // For now, return nullptr (OpenCPN will use default icon)
    return nullptr;
}

wxString opencpn_web_control_pi::GetCommonName() {
    return wxString("Web Control");
}

wxString opencpn_web_control_pi::GetShortDescription() {
    return wxString("REST API and WebSocket interface for remote control");
}

wxString opencpn_web_control_pi::GetLongDescription() {
    return wxString(
        "OpenCPN Web Control Plugin\n\n"
        "Provides a REST API and WebSocket interface for controlling "
        "OpenCPN remotely. Features include:\n"
        "- Real-time position streaming\n"
        "- Route and waypoint management\n"
        "- Remote navigation control\n\n"
        "Default endpoint: http://localhost:8080/api/v1/"
    );
}

//-----------------------------------------------------------------------------
// Event Handlers
//-----------------------------------------------------------------------------

void opencpn_web_control_pi::SetPositionFixEx(PlugIn_Position_Fix_Ex& pfix) {
    // Update navigation data with latest position fix
    m_nav_data.update(pfix);

    // Notify WebSocket clients if enabled
    if (m_websocket_enabled && m_web_server && m_server_running.load()) {
        m_web_server->BroadcastPositionUpdate(m_nav_data.snapshot());
    }
}

//-----------------------------------------------------------------------------
// Plugin Methods
//-----------------------------------------------------------------------------

NavigationData opencpn_web_control_pi::GetCurrentPosition() const {
    return m_nav_data.snapshot();
}

bool opencpn_web_control_pi::IsServerRunning() const {
    return m_server_running.load();
}

bool opencpn_web_control_pi::StartWebServer() {
    if (!m_web_server) {
        return false;
    }

    if (m_server_running.load()) {
        return true;  // Already running
    }

    bool success = m_web_server->Start();
    m_server_running.store(success);

    return success;
}

void opencpn_web_control_pi::StopWebServer() {
    if (m_web_server && m_server_running.load()) {
        m_web_server->Stop();
        m_server_running.store(false);
    }
}

void opencpn_web_control_pi::LoadConfig() {
    // TODO: Load from OpenCPN configuration system
    // For now, use defaults
    m_http_port = PluginDefaults::HTTP_PORT;
    m_bind_address = PluginDefaults::BIND_ADDRESS;
    m_websocket_enabled = PluginDefaults::ENABLE_WEBSOCKET;
    m_websocket_update_interval = PluginDefaults::WEBSOCKET_UPDATE_INTERVAL_MS;

    // In a full implementation, would use:
    // wxFileConfig* pConf = GetOCPNConfigObject();
    // if (pConf) {
    //     pConf->SetPath("/Settings/WebControl");
    //     pConf->Read("HttpPort", &m_http_port, PluginDefaults::HTTP_PORT);
    //     pConf->Read("BindAddress", &m_bind_address, PluginDefaults::BIND_ADDRESS);
    //     pConf->Read("WebSocketEnabled", &m_websocket_enabled, true);
    // }
}

void opencpn_web_control_pi::SaveConfig() {
    // TODO: Save to OpenCPN configuration system
    // In a full implementation, would use:
    // wxFileConfig* pConf = GetOCPNConfigObject();
    // if (pConf) {
    //     pConf->SetPath("/Settings/WebControl");
    //     pConf->Write("HttpPort", m_http_port);
    //     pConf->Write("BindAddress", m_bind_address);
    //     pConf->Write("WebSocketEnabled", m_websocket_enabled);
    // }
}
