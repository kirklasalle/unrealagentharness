cmake_minimum_required(VERSION 3.20)
project(UahEditorBridge LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

option(UAH_STANDALONE_MOCK "Build standalone loopback JSON-RPC bridge test binary without OldUnreal SDK" ON)
set(OLDUNREAL_SDK_DIR "" CACHE PATH "Path to OldUnreal 469e C++ SDK headers and 32-bit .lib files")

if(UAH_STANDALONE_MOCK)
    add_executable(UahBridgeMock src/UahBridgeServer.cpp src/UahBridgeServer.h src/UahBridgeProtocol.h)
    target_compile_definitions(UahBridgeMock PRIVATE UAH_STANDALONE_MOCK=1)
    if(WIN32)
        target_link_libraries(UahBridgeMock PRIVATE ws2_32 bcrypt advapi32)
    endif()
endif()

if(OLDUNREAL_SDK_DIR AND EXISTS "${OLDUNREAL_SDK_DIR}")
    add_library(UahEditorBridge SHARED
        src/UahEditorPlugin.cpp
        src/UahBridgeServer.cpp
        src/UahBridgeServer.h
        src/UahBridgeProtocol.h
    )
    target_compile_definitions(UahEditorBridge PRIVATE UAH_WITH_OLDUNREAL_SDK=1)
    target_include_directories(UahEditorBridge PRIVATE
        "${OLDUNREAL_SDK_DIR}/Core/Inc"
        "${OLDUNREAL_SDK_DIR}/Engine/Inc"
        "${OLDUNREAL_SDK_DIR}/Editor/Inc"
    )
    if(WIN32)
        target_link_libraries(UahEditorBridge PRIVATE
            ws2_32
            bcrypt
            advapi32
            "${OLDUNREAL_SDK_DIR}/Lib/Core.lib"
            "${OLDUNREAL_SDK_DIR}/Lib/Engine.lib"
            "${OLDUNREAL_SDK_DIR}/Lib/Editor.lib"
        )
    endif()
endif()
