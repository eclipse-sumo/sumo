# Collects the given targets and all their (transitive) static library dependencies into <result>,
# everything else they link (system libraries, imported targets, flags) goes to <result>_OTHERS
function(sumo_static_closure result)
    set(visited)
    set(others)
    set(todo ${ARGN})
    while (todo)
        list(GET todo 0 item)
        list(REMOVE_AT todo 0)
        set(is_static FALSE)
        if (TARGET ${item})
            get_target_property(item_type ${item} TYPE)
            get_target_property(item_imported ${item} IMPORTED)
            if (item_type STREQUAL "STATIC_LIBRARY" AND NOT item_imported)
                set(is_static TRUE)
            endif ()
        endif ()
        if (is_static)
            if (NOT item IN_LIST visited)
                list(APPEND visited ${item})
                get_target_property(item_deps ${item} INTERFACE_LINK_LIBRARIES)
                if (item_deps)
                    list(APPEND todo ${item_deps})
                endif ()
            endif ()
        elseif (NOT item IN_LIST others)
            list(APPEND others ${item})
        endif ()
    endwhile ()
    set(${result} ${visited} PARENT_SCOPE)
    set(${result}_OTHERS ${others} PARENT_SCOPE)
endfunction()

set(libsumostatic_STAT_SRCS
    Edge.cpp
    Edge.h
    Helper.cpp
    Helper.h
    InductionLoop.cpp
    InductionLoop.h
    Junction.cpp
    Junction.h
    Lane.cpp
    Lane.h
    LaneArea.cpp
    LaneArea.h
    MultiEntryExit.h
    MultiEntryExit.cpp
    Person.cpp
    Person.h
    POI.cpp
    POI.h
    Polygon.h
    Polygon.cpp
    Route.h
    Route.cpp
    Calibrator.h
    Calibrator.cpp
    BusStop.h
    BusStop.cpp
    ParkingArea.h
    ParkingArea.cpp
    ChargingStation.h
    ChargingStation.cpp
    RouteProbe.h
    RouteProbe.cpp
    Rerouter.h
    Rerouter.cpp
    VariableSpeedSign.h
    VariableSpeedSign.cpp
    MeanData.h
    MeanData.cpp
    OverheadWire.h
    OverheadWire.cpp
    Simulation.cpp
    Simulation.h
    Subscription.h
    StorageHelper.h
    TraCIConstants.h
    TraCIDefs.h
    TrafficLight.cpp
    TrafficLight.h
    Vehicle.cpp
    Vehicle.h
    VehicleType.cpp
    VehicleType.h
)

if (NOT ISOLATED_BUILD)
    set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY_DEBUG ${CMAKE_SOURCE_DIR}/bin)
    set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY_RELEASE ${CMAKE_SOURCE_DIR}/bin)
endif()
# libsumostatic contains a compiled version of src/libsumo without GUI.* and without HAVE_LIBSUMOGUI being defined
add_library(libsumostatic STATIC ${libsumostatic_STAT_SRCS})
add_dependencies(libsumostatic generate-version-h install_dll)
set_target_properties(libsumostatic PROPERTIES FOLDER "libsumo" PREFIX ""
    OUTPUT_NAME libsumostatic${BINARY_SUFFIX}
    OUTPUT_NAME_DEBUG libsumostatic${BINARY_SUFFIX}D)
target_link_libraries(libsumostatic PUBLIC traciserver netload microsim mesosim utils_sysframe)

# libsumo and the simulation libraries reference each other, so executables have to include all of libsumo*static
# (not only the referenced objects), which is done by linking it as a whole archive on ELF platforms
if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
    set(sumo_exe_libs -Wl,--whole-archive libsumostatic -Wl,--no-whole-archive PARENT_SCOPE)
else ()
    set(sumo_exe_libs libsumostatic PARENT_SCOPE)
endif ()

if (FOX_FOUND)
    # libsumoguistatic contains a compiled version of src/libsumo with HAVE_LIBSUMOGUI being defined
    # the define also affects code in Simulation and Helper so we need to recompile
    add_library(libsumoguistatic STATIC ${libsumostatic_STAT_SRCS} GUI.cpp GUI.h)
    add_dependencies(libsumoguistatic generate-version-h install_dll)
    set_target_properties(libsumoguistatic PROPERTIES FOLDER "libsumo" PREFIX ""
        OUTPUT_NAME libsumoguistatic${BINARY_SUFFIX}
        OUTPUT_NAME_DEBUG libsumoguistatic${BINARY_SUFFIX}D)
    target_compile_definitions(libsumoguistatic PUBLIC HAVE_LIBSUMOGUI)
    target_link_libraries(libsumoguistatic PUBLIC gui guinetload guisim mesogui utils_tests utils_gui_shortcuts
                          traciserver netload microsim mesosim utils_sysframe)
    if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
        set(sumo_gui_exe_libs -Wl,--whole-archive libsumoguistatic -Wl,--no-whole-archive PARENT_SCOPE)
    else ()
        set(sumo_gui_exe_libs libsumoguistatic PARENT_SCOPE)
    endif ()

    # for libsumocpp we need to recompile a third time to make sure everything is in the public interface
    add_library(libsumocpp SHARED ${libsumostatic_STAT_SRCS} GUI.cpp GUI.h)
    target_compile_definitions(libsumocpp PUBLIC HAVE_LIBSUMOGUI)
    set(sumo_main_lib libsumoguistatic)
    set(sumo_cpp_deps gui guinetload guisim mesogui utils_tests utils_gui_shortcuts traciserver netload microsim mesosim utils_sysframe)
else ()
    add_library(libsumocpp SHARED ${libsumostatic_STAT_SRCS})
    set(sumo_main_lib libsumostatic)
    set(sumo_cpp_deps traciserver netload microsim mesosim utils_sysframe)
endif()
# the shared library has to contain every object file of its (static) dependencies
sumo_static_closure(sumo_closure ${sumo_cpp_deps})
if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
    set(sumo_whole_archive -Wl,--whole-archive ${sumo_closure} -Wl,--no-whole-archive ${sumo_closure_OTHERS})
else ()
    set(sumo_whole_archive ${sumo_cpp_deps})
endif ()
set(sumo_link_libraries ${sumo_whole_archive} ${sumo_main_lib})
target_link_libraries(libsumocpp PRIVATE ${sumo_whole_archive})
# TODO libsumocpp may contain GUI or not, you cannot tell from the name
add_dependencies(libsumocpp generate-version-h install_dll)

set_target_properties(libsumocpp PROPERTIES FOLDER "libsumo" PREFIX ""
    OUTPUT_NAME libsumocpp${BINARY_SUFFIX}
    OUTPUT_NAME_DEBUG libsumocpp${BINARY_SUFFIX}D)
target_include_directories(libsumocpp PUBLIC $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/src>)
install(TARGETS libsumocpp EXPORT SUMOConfig COMPONENT runtime
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
    INCLUDES DESTINATION ${CMAKE_INSTALL_INCLUDEDIR}
)

if (SWIG_FOUND)
    include(${SWIG_USE_FILE})
    set_source_files_properties(libsumo.i PROPERTIES CPLUSPLUS ON)
    file(GLOB LIBSUMO_HEADERS "${CMAKE_CURRENT_SOURCE_DIR}/*.h")
    if (ENABLE_JAVA_BINDINGS)
        find_package(Java)
        find_package(JNI)
        if(JAVA_FOUND AND JNI_FOUND)
            include(UseJava)
            include_directories(${JNI_INCLUDE_DIRS})
            set(CMAKE_SWIG_FLAGS -package org.eclipse.sumo.libsumo)
            if (FOX_FOUND)
                set(CMAKE_SWIG_FLAGS ${CMAKE_SWIG_FLAGS} -DHAVE_LIBSUMOGUI)
            endif()
            set(CMAKE_SWIG_OUTDIR ${CMAKE_CURRENT_BINARY_DIR}/java)
            set(SWIG_CLEAN_STAMP ${CMAKE_CURRENT_BINARY_DIR}/java.cleaned)
            add_custom_command(OUTPUT ${SWIG_CLEAN_STAMP}
                COMMAND ${CMAKE_COMMAND} -E ${remove_command} ${CMAKE_SWIG_OUTDIR}
                COMMAND ${CMAKE_COMMAND} -E touch ${SWIG_CLEAN_STAMP}
                DEPENDS libsumo.i libsumo_typemap.i ${LIBSUMO_HEADERS}
                COMMENT "Cleaning SWIG libsumo java output directory")
            set(SWIG_MODULE_libsumojni_EXTRA_DEPS ${SWIG_CLEAN_STAMP})
            SWIG_ADD_LIBRARY(libsumojni LANGUAGE java SOURCES libsumo.i)
            if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
                set_source_files_properties(${swig_generated_file_fullname} PROPERTIES COMPILE_FLAGS "-Wno-strict-aliasing")
            endif()
            target_link_libraries(libsumojni ${sumo_link_libraries})
            if (MVN_EXECUTABLE)
                set(MAVEN_PACKAGE_STAMP "libsumo-jar-$<CONFIG>.stamp")
                add_custom_command(OUTPUT "${MAVEN_PACKAGE_STAMP}"
                    COMMAND ${Python_EXECUTABLE} ${SUMO_TOOLS_DIR}/traci/rebuildConstants.py -o java/Constants.java -j org.eclipse.sumo.libsumo.Constants
                    COMMAND ${CMAKE_COMMAND} -E ${remove_command} src/main/java/org/eclipse/sumo/libsumo
                    COMMAND ${CMAKE_COMMAND} -E make_directory src/main/java/org/eclipse/sumo/libsumo
                    COMMAND ${CMAKE_COMMAND} -E copy_directory java src/main/java/org/eclipse/sumo/libsumo
                    COMMAND ${Python_EXECUTABLE} ${SUMO_TOOLS_DIR}/build_config/pom.py libsumo $<TARGET_FILE_DIR:libsumojni>
                    COMMAND ${MVN_COMMAND_PREFIX} ${MVN_EXECUTABLE} ${MVN_REPO} ${MVN_OPTS} --batch-mode package source:jar
                    COMMAND ${CMAKE_COMMAND} -E touch "${MAVEN_PACKAGE_STAMP}"
                    DEPENDS libsumojni
                    WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}
                    VERBATIM
                )
                add_custom_target(libsumo-jar ${MAVEN_PACKAGE_ALL} DEPENDS "${MAVEN_PACKAGE_STAMP}")
                set_target_properties(libsumo-jar PROPERTIES FOLDER "java")
            elseif(ENABLE_MAVEN_PACKAGING)
                message(WARNING "Could not build libsumo jar, maven was not found.")
            endif()
            set_target_properties(libsumojni PROPERTIES FOLDER "libsumo")
            install(TARGETS libsumojni DESTINATION bin LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR})
        endif()
    endif(ENABLE_JAVA_BINDINGS)

    if (ENABLE_CS_BINDINGS)
        set(CS_NAMESPACE Eclipse.Sumo.Libsumo)
        set(CMAKE_SWIG_FLAGS -namespace ${CS_NAMESPACE})
        if (FOX_FOUND)
            set(CMAKE_SWIG_FLAGS ${CMAKE_SWIG_FLAGS} -DHAVE_LIBSUMOGUI)
        endif()
        set(CMAKE_SWIG_OUTDIR ${CMAKE_CURRENT_BINARY_DIR}/${CS_NAMESPACE})
        set(SWIG_MODULE_libsumocs_EXTRA_DEPS ${LIBSUMO_HEADERS} libsumo_typemap.i)
        SWIG_ADD_LIBRARY(libsumocs LANGUAGE CSharp SOURCES libsumo.i)
        if ((GNU_COMPILER OR CLANG_COMPILER) AND NOT APPLE)
            set_source_files_properties(${swig_generated_file_fullname} PROPERTIES COMPILE_FLAGS "-Wno-strict-aliasing")
        endif()
        target_link_libraries(libsumocs ${sumo_link_libraries})
        ADD_CUSTOM_COMMAND(TARGET libsumocs POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E tar "cf" "$<TARGET_FILE_DIR:libsumocs>/libsumocs-sources.zip" --format=zip "${CS_NAMESPACE}"
        )
        set_target_properties(libsumocs PROPERTIES FOLDER "libsumo" PREFIX "")
        install(TARGETS libsumocs DESTINATION bin LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR})
        # Ship the SWIG-generated C# sources alongside the binary so consumers
        # can build against them. Used by the WIX/CPack installer (see
        # build_config/cmake_modules/SUMOCPack.cmake), but harmless otherwise.
        if (MSVC)
            install(DIRECTORY ${CMAKE_SWIG_OUTDIR} DESTINATION include
                    COMPONENT include_files)
        endif ()
    endif(ENABLE_CS_BINDINGS)

    if (ENABLE_C_BINDINGS)
        set(CMAKE_SWIG_FLAGS -namespace libsumoc -nocxx)
        set(CMAKE_SWIG_OUTDIR ${CMAKE_CURRENT_BINARY_DIR}/c)
        set(SWIG_MODULE_libsumoc_EXTRA_DEPS ${LIBSUMO_HEADERS} libsumo_typemap.i)
        SWIG_ADD_LIBRARY(libsumoc LANGUAGE C SOURCES libsumo.i)
        target_link_libraries(libsumoc ${sumo_link_libraries})
        set_target_properties(libsumoc PROPERTIES FOLDER "libsumo" PREFIX "")
        install(TARGETS libsumoc DESTINATION bin LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR})
    endif(ENABLE_C_BINDINGS)

    if (ENABLE_PYTHON_BINDINGS)
        if (Python_Development.Module_FOUND)
            set(CMAKE_SWIG_FLAGS -keyword) # is necessary for using keyword args
            # other options which should be evaluated: -builtin, -modern, -extranative
            if (FOX_FOUND)
                set(CMAKE_SWIG_FLAGS ${CMAKE_SWIG_FLAGS} -DHAVE_LIBSUMOGUI)
            endif()
            set(SWIG_OUTFILE_DIR ${CMAKE_CURRENT_BINARY_DIR})
            set(CMAKE_SWIG_OUTDIR ${CMAKE_BINARY_DIR}/tools/libsumo)
            configure_file(${CMAKE_SOURCE_DIR}/pysrc/libsumo/__init__.py ${CMAKE_SWIG_OUTDIR}/__init__.py COPYONLY)
            foreach(_dir "" _DEBUG _RELEASE _RELWITHDEBINFO)
                set(CMAKE_LIBRARY_OUTPUT_DIRECTORY${_dir} ${CMAKE_SWIG_OUTDIR})
            endforeach()
            set(SWIG_MODULE_libsumo_EXTRA_DEPS ${LIBSUMO_HEADERS} libsumo_typemap.i)
            if (CLANG_COMPILER)
                set_property(SOURCE libsumo.i PROPERTY GENERATED_COMPILE_OPTIONS "-Wno-deprecated-declarations")
            endif()
            SWIG_ADD_LIBRARY(libsumo LANGUAGE python SOURCES libsumo.i)
            add_dependencies(${SWIG_MODULE_libsumo_REAL_NAME} generate-version-h install_dll)
            target_link_libraries(libsumo ${sumo_link_libraries} Python::Module)
            if (NOT ISOLATED_BUILD)
                add_custom_command(TARGET libsumo POST_BUILD COMMAND ${CMAKE_COMMAND} -E
                                   $<IF:$<CONFIG:Release>,copy_directory,echo> ${CMAKE_SWIG_OUTDIR} ${CMAKE_SOURCE_DIR}/tools/libsumo)
            endif()
            if (NOT ${PYTHON_BUILD_MISSING})
                # no isolated build here because we need to be able to do it offline (on open build service, launchpad etc.)
                install(CODE "
                    execute_process(COMMAND ${Python_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/build_config/version.py --pep440 ${CMAKE_SOURCE_DIR}/build_config/pyproject/libsumo_local.toml pyproject.toml
                                    WORKING_DIRECTORY ${CMAKE_BINARY_DIR})
                    execute_process(COMMAND ${Python_EXECUTABLE} -m pip install --no-build-isolation --prefix=\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX} -f ${CMAKE_BINARY_DIR} --no-index .
                                    WORKING_DIRECTORY ${CMAKE_BINARY_DIR})
                " COMPONENT python_package EXCLUDE_FROM_ALL)
            endif()
        endif()
    endif(ENABLE_PYTHON_BINDINGS)

endif(SWIG_FOUND)
