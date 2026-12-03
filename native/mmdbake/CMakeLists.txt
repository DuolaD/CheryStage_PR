cmake_minimum_required(VERSION 3.15)
if(APPLE AND NOT DEFINED CMAKE_OSX_DEPLOYMENT_TARGET)
    set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "Minimum macOS deployment target")
endif()
project(mmdbake CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

find_package(Threads REQUIRED)

set(BULLET_SRC ${CMAKE_SOURCE_DIR}/third_party/bullet3/src)
set(SABA_DIR   ${CMAKE_SOURCE_DIR}/third_party/saba)

# ---- Bullet (only the parts MMD physics needs) ----
file(GLOB_RECURSE BULLET_SOURCES
    ${BULLET_SRC}/LinearMath/*.cpp
    ${BULLET_SRC}/BulletCollision/*.cpp
    ${BULLET_SRC}/BulletDynamics/*.cpp)
add_library(bullet STATIC ${BULLET_SOURCES})
target_include_directories(bullet PUBLIC ${BULLET_SRC})
target_compile_definitions(bullet PUBLIC BT_THREADSAFE=1)
target_compile_options(bullet PRIVATE -w)
target_link_libraries(bullet PUBLIC Threads::Threads)

# ---- saba (MMD model / motion / physics) ----
file(GLOB SABA_SOURCES
    ${SABA_DIR}/src/Saba/Base/*.cpp
    ${SABA_DIR}/src/Saba/Model/MMD/*.cpp)
add_library(saba STATIC ${SABA_SOURCES})
target_include_directories(saba PUBLIC
    ${SABA_DIR}/src
    ${SABA_DIR}/external/glm/include
    ${SABA_DIR}/external/spdlog/include)
target_compile_definitions(saba PUBLIC
    GLM_ENABLE_EXPERIMENTAL
    $<$<PLATFORM_ID:Windows>:UNICODE;_UNICODE;NOMINMAX;_CRT_SECURE_NO_WARNINGS>)
target_compile_options(saba PRIVATE -w)
target_link_libraries(saba PUBLIC bullet)

# ---- mmdbake CLI ----
add_executable(mmdbake src/main.cpp src/scene.cpp src/stream_io.cpp src/fields.cpp src/ticks.cpp)
target_link_libraries(mmdbake PRIVATE saba)
if(MINGW)
    target_link_options(mmdbake PRIVATE -static -municode)
elseif(MSVC)
    target_compile_options(bullet PRIVATE /utf-8)
    target_compile_options(saba PRIVATE /utf-8)
    target_compile_options(mmdbake PRIVATE /utf-8)
    set_property(TARGET bullet saba mmdbake PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()
