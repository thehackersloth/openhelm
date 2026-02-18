##---------------------------------------------------------------------------
## OpenCPN Web Control Plugin - CMake Build Configuration
##---------------------------------------------------------------------------

cmake_minimum_required(VERSION 3.12)

project(opencpn_web_control_pi
    VERSION 0.1.0
    DESCRIPTION "OpenCPN Web Control Plugin - REST API and WebSocket interface"
    LANGUAGES CXX
)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Build type defaults
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Release" CACHE STRING "Build type" FORCE)
endif()

##---------------------------------------------------------------------------
## Options
##---------------------------------------------------------------------------

option(BUILD_SHARED_LIBS "Build shared libraries" ON)
option(OPENCPN_WEB_CONTROL_USE_SYSTEM_HTTPLIB "Use system cpp-httplib" OFF)
option(OPENCPN_WEB_CONTROL_ENABLE_SSL "Enable SSL/TLS support" OFF)

##---------------------------------------------------------------------------
## OpenCPN SDK Detection
##---------------------------------------------------------------------------

# Try to find OpenCPN SDK
# This can be set via -DOPENCPN_PREFIX=/path/to/opencpn
if(NOT DEFINED OPENCPN_PREFIX)
    if(DEFINED ENV{OPENCPN_PREFIX})
        set(OPENCPN_PREFIX $ENV{OPENCPN_PREFIX})
    elseif(EXISTS "/usr/local/lib/opencpn")
        set(OPENCPN_PREFIX "/usr/local")
    elseif(EXISTS "/usr/lib/opencpn")
        set(OPENCPN_PREFIX "/usr")
    endif()
endif()

if(OPENCPN_PREFIX)
    set(OPENCPN_INCLUDE_DIR "${OPENCPN_PREFIX}/include/opencpn")
    set(OPENCPN_LIB_DIR "${OPENCPN_PREFIX}/lib/opencpn")
    message(STATUS "OpenCPN SDK prefix: ${OPENCPN_PREFIX}")
else()
    message(WARNING "OpenCPN SDK not found. Set OPENCPN_PREFIX to the OpenCPN installation directory.")
    # Create minimal stubs for development
    set(OPENCPN_INCLUDE_DIR "${CMAKE_SOURCE_DIR}/opencpn-sdk-stub")
endif()

##---------------------------------------------------------------------------
## Dependencies
##---------------------------------------------------------------------------

find_package(Threads REQUIRED)

# cpp-httplib
if(OPENCPN_WEB_CONTROL_USE_SYSTEM_HTTPLIB)
    find_package(httplib REQUIRED)
    set(HTTPLIB_TARGET httplib::httplib)
else()
    # Use FetchContent to download cpp-httplib
    include(FetchContent)
    FetchContent_Declare(
        httplib
        GIT_REPOSITORY https://github.com/yhirose/cpp-httplib.git
        GIT_TAG v0.14.3
    )
    FetchContent_MakeAvailable(httplib)
    set(HTTPLIB_TARGET httplib::httplib)
endif()

# nlohmann/json for JSON handling
FetchContent_Declare(
    json
    GIT_REPOSITORY https://github.com/nlohmann/json.git
    GIT_TAG v3.11.3
)
FetchContent_MakeAvailable(json)

# OpenSSL (optional, for HTTPS)
if(OPENCPN_WEB_CONTROL_ENABLE_SSL)
    find_package(OpenSSL REQUIRED)
    add_definitions(-DCPPHTTPLIB_OPENSSL_SUPPORT)
endif()

##---------------------------------------------------------------------------
## Plugin Sources
##---------------------------------------------------------------------------

set(PLUGIN_SOURCES
    src/opencpn_web_control_pi.cpp
    src/web_server.cpp
    src/api_handlers.cpp
)

set(PLUGIN_HEADERS
    src/opencpn_web_control_pi.h
    src/web_server.h
    src/api_handlers.h
)

##---------------------------------------------------------------------------
## Plugin Target
##---------------------------------------------------------------------------

add_library(${PROJECT_NAME} SHARED
    ${PLUGIN_SOURCES}
    ${PLUGIN_HEADERS}
)

target_include_directories(${PROJECT_NAME}
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/src
        ${OPENCPN_INCLUDE_DIR}
)

target_link_libraries(${PROJECT_NAME}
    PRIVATE
        ${HTTPLIB_TARGET}
        nlohmann_json::nlohmann_json
        Threads::Threads
)

if(OPENCPN_WEB_CONTROL_ENABLE_SSL)
    target_link_libraries(${PROJECT_NAME} PRIVATE OpenSSL::SSL OpenSSL::Crypto)
endif()

# Platform-specific settings
if(WIN32)
    target_link_libraries(${PROJECT_NAME} PRIVATE ws2_32)
    target_compile_definitions(${PROJECT_NAME} PRIVATE
        _CRT_SECURE_NO_WARNINGS
        NOMINMAX
    )
elseif(APPLE)
    set_target_properties(${PROJECT_NAME} PROPERTIES
        SUFFIX ".dylib"
        INSTALL_RPATH "@loader_path"
    )
else()
    # Linux
    set_target_properties(${PROJECT_NAME} PROPERTIES
        INSTALL_RPATH "$ORIGIN"
    )
endif()

# Output naming
set_target_properties(${PROJECT_NAME} PROPERTIES
    OUTPUT_NAME "opencpn_web_control_pi"
    PREFIX ""
)

##---------------------------------------------------------------------------
## Installation
##---------------------------------------------------------------------------

# Default plugin installation directory
if(NOT DEFINED PLUGIN_INSTALL_DIR)
    if(WIN32)
        set(PLUGIN_INSTALL_DIR "plugins")
    elseif(APPLE)
        set(PLUGIN_INSTALL_DIR "OpenCPN.app/Contents/PlugIns")
    else()
        set(PLUGIN_INSTALL_DIR "lib/opencpn")
    endif()
endif()

install(TARGETS ${PROJECT_NAME}
    LIBRARY DESTINATION ${PLUGIN_INSTALL_DIR}
    RUNTIME DESTINATION ${PLUGIN_INSTALL_DIR}
)

# Install data files (web assets, etc.)
if(EXISTS "${CMAKE_SOURCE_DIR}/data")
    install(DIRECTORY data/
        DESTINATION ${PLUGIN_INSTALL_DIR}/opencpn_web_control_pi
    )
endif()

##---------------------------------------------------------------------------
## Development helpers
##---------------------------------------------------------------------------

# Generate compile_commands.json for IDEs
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Create OpenCPN SDK stub for standalone development
if(NOT EXISTS "${OPENCPN_INCLUDE_DIR}/ocpn_plugin.h")
    message(STATUS "Creating OpenCPN SDK stub for development...")
    file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/opencpn-sdk-stub")
    file(WRITE "${CMAKE_SOURCE_DIR}/opencpn-sdk-stub/ocpn_plugin.h"
"// OpenCPN Plugin SDK Stub - For development only
#ifndef _OCPN_PLUGIN_H_
#define _OCPN_PLUGIN_H_

#include <string>

// Minimal OpenCPN plugin API version
#define OCPN_API_VERSION_MAJOR 1
#define OCPN_API_VERSION_MINOR 18

// Plugin capability flags
#define WANTS_NMEA_SENTENCES         0x00000002
#define WANTS_NMEA_EVENTS            0x00000004
#define WANTS_PREFERENCES            0x00000008
#define WANTS_CONFIG                 0x00000010
#define WANTS_TOOLBAR_CALLBACK       0x00000020
#define INSTALLS_TOOLBAR_TOOL        0x00000040
#define WANTS_CURSOR_LATLON          0x00000080
#define WANTS_LATE_INIT              0x00010000
#define INSTALLS_CONTEXTMENU_ITEMS   0x00020000
#define WANTS_OVERLAY_CALLBACK       0x00040000

class wxWindow;
class wxBitmap;
class wxString;
class wxAuiManager;

// Base plugin class
class opencpn_plugin {
public:
    opencpn_plugin(void *ppimgr) {}
    virtual ~opencpn_plugin() {}

    virtual int Init() { return 0; }
    virtual bool DeInit() { return true; }

    virtual int GetAPIVersionMajor() { return OCPN_API_VERSION_MAJOR; }
    virtual int GetAPIVersionMinor() { return OCPN_API_VERSION_MINOR; }
    virtual int GetPlugInVersionMajor() { return 0; }
    virtual int GetPlugInVersionMinor() { return 1; }

    virtual wxBitmap *GetPlugInBitmap() { return nullptr; }
    virtual wxString GetCommonName() { return wxString(); }
    virtual wxString GetShortDescription() { return wxString(); }
    virtual wxString GetLongDescription() { return wxString(); }
};

// Extended plugin class (API 1.8+)
class opencpn_plugin_18 : public opencpn_plugin {
public:
    opencpn_plugin_18(void *ppimgr) : opencpn_plugin(ppimgr) {}
    virtual ~opencpn_plugin_18() {}

    virtual bool RenderOverlay(wxDC &dc, PlugIn_ViewPort *vp) { return false; }
    virtual bool RenderGLOverlay(wxGLContext *pcontext, PlugIn_ViewPort *vp) { return false; }
    virtual void SetCursorLatLon(double lat, double lon) {}
    virtual void SetCurrentViewPort(PlugIn_ViewPort &vp) {}
};

// ViewPort structure
class PlugIn_ViewPort {
public:
    double clat, clon;
    double view_scale_ppm;
    double skew;
    double rotation;
    int pix_width, pix_height;
    double lat_min, lat_max, lon_min, lon_max;
};

// NMEA sentence structure
struct PlugIn_Position_Fix_Ex {
    double Lat;
    double Lon;
    double Cog;
    double Sog;
    double Var;
    double Hdm;
    double Hdt;
    int FixTime;
    int nSats;
};

#endif // _OCPN_PLUGIN_H_
")
endif()

##---------------------------------------------------------------------------
## Summary
##---------------------------------------------------------------------------

message(STATUS "")
message(STATUS "OpenCPN Web Control Plugin Configuration Summary")
message(STATUS "================================================")
message(STATUS "  Version:          ${PROJECT_VERSION}")
message(STATUS "  Build type:       ${CMAKE_BUILD_TYPE}")
message(STATUS "  C++ Standard:     C++${CMAKE_CXX_STANDARD}")
message(STATUS "  OpenCPN SDK:      ${OPENCPN_INCLUDE_DIR}")
message(STATUS "  SSL Support:      ${OPENCPN_WEB_CONTROL_ENABLE_SSL}")
message(STATUS "  Install prefix:   ${CMAKE_INSTALL_PREFIX}")
message(STATUS "  Plugin dir:       ${PLUGIN_INSTALL_DIR}")
message(STATUS "")
