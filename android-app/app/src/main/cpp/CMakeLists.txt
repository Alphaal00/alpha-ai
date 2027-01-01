cmake_minimum_required(VERSION 3.22.1)
project(alpha_jni LANGUAGES CXX)

set(ALPHA_CORE_LIBRARY
    "${CMAKE_CURRENT_SOURCE_DIR}/../jniLibs/${ANDROID_ABI}/libalpha_core_android.so")
if(NOT EXISTS "${ALPHA_CORE_LIBRARY}")
    message(FATAL_ERROR "Missing Rust ALPHA CORE Android library: ${ALPHA_CORE_LIBRARY}")
endif()

add_library(alpha_core_android SHARED IMPORTED)
set_target_properties(alpha_core_android PROPERTIES
    IMPORTED_LOCATION "${ALPHA_CORE_LIBRARY}")

add_library(alpha_jni SHARED alpha_jni.cpp)
target_compile_features(alpha_jni PRIVATE cxx_std_17)
target_include_directories(alpha_jni PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../core/alpha-core/include")
target_link_libraries(alpha_jni PRIVATE alpha_core_android log)
