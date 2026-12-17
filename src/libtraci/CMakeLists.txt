set(libtracistatic_STAT_SRCS
    Connection.cpp
    Connection.h
    Domain.h
    Edge.cpp
    GUI.cpp
    InductionLoop.cpp
    Junction.cpp
    Lane.cpp
    LaneArea.cpp
    MultiEntryExit.cpp
    Person.cpp
    POI.cpp
    Polygon.cpp
    Route.cpp
    Calibrator.cpp
    BusStop.cpp
    ParkingArea.cpp
    ChargingStation.cpp
    RouteProbe.cpp
    Rerouter.cpp
    VariableSpeedSign.cpp
    MeanData.cpp
    OverheadWire.cpp
    Simulation.cpp
    TrafficLight.cpp
    Vehicle.cpp
    VehicleType.cpp
)

if (NOT ISOLATED_BUILD)
    set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY_DEBUG ${CMAKE_SOURCE_DIR}/bin)
    set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY_RELEASE ${CMAKE_SOURCE_DIR}/bin)
endif()
add_library(libtracistatic STATIC ${libtracistatic_STAT_SRCS})
add_dependencies(libtracistatic generate-version-h install_dll)
set_target_properties(libtracistatic PROPERTIES FOLDER "libtraci" PREFIX ""
    OUTPUT_NAME libtracistatic${BINARY_SUFFIX}
    OUTPUT_NAME_DEBUG libtracistatic${BINARY_SUFFIX}D)

if (WIN32)
    set(libtcpip foreign_tcpip ws2_32)
else()
    set(libtcpip foreign_tcpip)
endif()

add_library(libtracicpp SHARED ${libtracistatic_STAT_SRCS})
set_target_properties(libtracicpp PROPERTIES FOLDER "libtraci" PREFIX ""
    OUTPUT_NAME libtracicpp${BINARY_SUFFIX}
    OUTPUT_NAME_DEBUG libtracicpp${BINARY_SUFFIX}D)
target_include_directories(libtracicpp PUBLIC $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/src>)
install(TARGETS libtracicpp EXPORT SUMOConfig COMPONENT runtime
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
    INCLUDES DESTINATION ${CMAKE_INSTALL_INCLUDEDIR}
)

if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
    target_link_libraries(libtracicpp PRIVATE -Wl,--whole-archive ${libtcpip} -Wl,--no-whole-archive)
else ()
    target_link_libraries(libtracicpp PRIVATE ${libtcpip})
endif()

if (SWIG_FOUND)
    include(${SWIG_USE_FILE})
    set_source_files_properties(libtraci.i PROPERTIES CPLUSPLUS ON)
    file(GLOB libtraci_HEADERS "${CMAKE_CURRENT_SOURCE_DIR}/../libsumo/*.h")
    if (ENABLE_JAVA_BINDINGS)
        find_package(Java)
        find_package(JNI)
        if(JAVA_FOUND AND JNI_FOUND)
            include(UseJava)
            include_directories(${JNI_INCLUDE_DIRS})
            set(CMAKE_SWIG_FLAGS -package org.eclipse.sumo.libtraci)
            set(CMAKE_SWIG_OUTDIR ${CMAKE_CURRENT_BINARY_DIR}/java)
            set(SWIG_CLEAN_STAMP ${CMAKE_CURRENT_BINARY_DIR}/java.cleaned)
            add_custom_command(OUTPUT ${SWIG_CLEAN_STAMP}
                COMMAND ${CMAKE_COMMAND} -E ${remove_command} ${CMAKE_SWIG_OUTDIR}
                COMMAND ${CMAKE_COMMAND} -E touch ${SWIG_CLEAN_STAMP}
                DEPENDS libtraci.i ../libsumo/libsumo_typemap.i ${libtraci_HEADERS}
                COMMENT "Cleaning SWIG libtraci java output directory")
            set(SWIG_MODULE_libtracijni_EXTRA_DEPS ${SWIG_CLEAN_STAMP})
            if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
                set_property(SOURCE libtraci.i PROPERTY GENERATED_COMPILE_OPTIONS "-Wno-strict-aliasing")
            endif()
            SWIG_ADD_LIBRARY(libtracijni LANGUAGE java SOURCES libtraci.i)
            set_property(TARGET libtracijni APPEND PROPERTY ADDITIONAL_CLEAN_FILES
                "${CMAKE_SWIG_OUTDIR}"
                "${CMAKE_CURRENT_BINARY_DIR}/src/main/java/org/eclipse/sumo/libtraci")
            if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
                target_link_libraries(libtracijni -Wl,--whole-archive libtracistatic ${libtcpip} -Wl,--no-whole-archive)
            else()
                target_link_libraries(libtracijni libtracistatic ${libtcpip})
            endif()
            if (MVN_EXECUTABLE)
                ADD_CUSTOM_COMMAND(TARGET libtracijni POST_BUILD
                    COMMAND ${Python_EXECUTABLE} ${SUMO_TOOLS_DIR}/traci/rebuildConstants.py -o java/Constants.java -j org.eclipse.sumo.libtraci.Constants
                    COMMAND ${CMAKE_COMMAND} -E ${remove_command} src/main/java/org/eclipse/sumo/libtraci
                    COMMAND ${CMAKE_COMMAND} -E make_directory src/main/java/org/eclipse/sumo/libtraci
                    COMMAND ${CMAKE_COMMAND} -E copy_directory java src/main/java/org/eclipse/sumo/libtraci
                    COMMAND ${Python_EXECUTABLE} ${SUMO_TOOLS_DIR}/build_config/pom.py libtraci $<TARGET_FILE_DIR:libtracijni>
                    COMMAND ${MVN_COMMAND_PREFIX} ${MVN_EXECUTABLE} ${MVN_REPO} ${MVN_OPTS} --batch-mode package source:jar
                )
                # this dependency avoids concurrent maven access to the repo
                add_dependencies(libtracijni libsumojni)
            else()
                message(WARNING "Could not build libtraci jar, maven was not found.")
            endif()
            set_target_properties(libtracijni PROPERTIES FOLDER "libtraci")
            install(TARGETS libtracijni DESTINATION bin LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR})
        endif()
    endif()

    if (ENABLE_CS_BINDINGS)
        set(CS_NAMESPACE Eclipse.Sumo.Libtraci)
        set(CMAKE_SWIG_FLAGS -namespace ${CS_NAMESPACE})
        set(CMAKE_SWIG_OUTDIR ${CMAKE_CURRENT_BINARY_DIR}/${CS_NAMESPACE})
        set(SWIG_MODULE_libtracics_EXTRA_DEPS ${libtraci_HEADERS} ../libsumo/libsumo_typemap.i)
        if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
            set_property(SOURCE libtraci.i PROPERTY GENERATED_COMPILE_OPTIONS "-Wno-strict-aliasing")
        endif()
        SWIG_ADD_LIBRARY(libtracics LANGUAGE CSharp SOURCES libtraci.i)
        set_property(TARGET libtracics APPEND PROPERTY ADDITIONAL_CLEAN_FILES "${CMAKE_SWIG_OUTDIR}")
        if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
            target_link_libraries(libtracics -Wl,--whole-archive libtracistatic ${libtcpip} -Wl,--no-whole-archive)
        else()
            target_link_libraries(libtracics libtracistatic ${libtcpip})
        endif()
        ADD_CUSTOM_COMMAND(TARGET libtracics POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E tar "cf" "$<TARGET_FILE_DIR:libtracics>/libtracics-sources.zip" --format=zip "${CS_NAMESPACE}"
        )
        set_target_properties(libtracics PROPERTIES FOLDER "libtraci" PREFIX "")
        install(TARGETS libtracics DESTINATION bin LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR})
        # Ship the SWIG-generated C# sources alongside the binary so consumers
        # can build against them. Used by the WIX/CPack installer (see
        # build_config/cmake_modules/SUMOCPack.cmake), but harmless otherwise.
        if (MSVC)
            install(DIRECTORY ${CMAKE_SWIG_OUTDIR} DESTINATION include
                    COMPONENT include_files)
        endif ()
    endif()

    if (ENABLE_PYTHON_BINDINGS)
        if (Python_Development.Module_FOUND)
            set(CMAKE_SWIG_FLAGS "-keyword") # is necessary for using keyword args
            # other options which should be evaluated: -builtin, -modern, -extranative
            set(SWIG_OUTFILE_DIR ${CMAKE_CURRENT_BINARY_DIR})
            set(CMAKE_SWIG_OUTDIR ${CMAKE_BINARY_DIR}/tools/libtraci)
            configure_file(${CMAKE_SOURCE_DIR}/pysrc/libtraci/__init__.py ${CMAKE_SWIG_OUTDIR}/__init__.py COPYONLY)
            foreach(_dir "" _DEBUG _RELEASE _RELWITHDEBINFO)
                set(CMAKE_LIBRARY_OUTPUT_DIRECTORY${_dir} ${CMAKE_SWIG_OUTDIR})
            endforeach()
            set(SWIG_MODULE_libtraci_EXTRA_DEPS ${libtraci_HEADERS} ../libsumo/libsumo_typemap.i)
            if (GNU_COMPILER)
                set_property(SOURCE libsumo.i PROPERTY GENERATED_COMPILE_OPTIONS "-Wno-free-nonheap-object")
            endif()
            if (CLANG_COMPILER)
                set_property(SOURCE libtraci.i PROPERTY GENERATED_COMPILE_OPTIONS "-Wno-deprecated-declarations")
            endif()
            SWIG_ADD_LIBRARY(libtraci LANGUAGE python SOURCES libtraci.i)
            target_link_libraries(libtraci libtracistatic ${libtcpip} Python::Module)
            if (NOT ISOLATED_BUILD)
                add_custom_command(TARGET libtraci POST_BUILD COMMAND ${CMAKE_COMMAND} -E
                                   $<IF:$<CONFIG:Release>,copy_directory,echo> ${CMAKE_SWIG_OUTDIR} ${CMAKE_SOURCE_DIR}/tools/libtraci)
            endif()
        endif()
    endif(ENABLE_PYTHON_BINDINGS)

endif()
