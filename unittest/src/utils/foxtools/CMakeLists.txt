add_executable(testfoxtools MFXWorkerThreadTest.cpp)
setTestProperties(testfoxtools utils_foxtools ${FOX_LIBRARY})

if (CMAKE_CXX_LINK_GROUP_USING_RESCAN_SUPPORTED OR CMAKE_LINK_GROUP_USING_RESCAN_SUPPORTED)
    # FileHelpers references may be introduced after utils_common has been scanned.
    target_link_libraries(testfoxtools
        "$<LINK_GROUP:RESCAN,utils_common,utils_iodevices,utils_geom,utils_options,utils_xml>")
endif ()
