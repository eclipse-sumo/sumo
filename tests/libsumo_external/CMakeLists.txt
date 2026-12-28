cmake_minimum_required(VERSION 3.20)
project(LibsumoConsumer LANGUAGES CXX)

find_package(SUMO CONFIG REQUIRED NO_DEFAULT_PATH)
add_executable(libsumo_consumer main.cpp)
target_compile_features(libsumo_consumer PRIVATE cxx_std_17)
target_link_libraries(libsumo_consumer PRIVATE SUMO::libsumocpp)

enable_testing()
if (WIN32)
    add_test(NAME libsumo_consumer COMMAND "${CMAKE_COMMAND}" -E env
        "PATH=$<TARGET_FILE_DIR:SUMO::libsumocpp>;${SUMO_INSTALL_BIN};$ENV{PATH}"
        "$<TARGET_FILE:libsumo_consumer>")
else ()
    add_test(NAME libsumo_consumer COMMAND libsumo_consumer)
endif ()
