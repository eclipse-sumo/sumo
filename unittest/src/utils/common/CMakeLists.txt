add_executable(testcommon
        FileHelpersTest.cpp
        RandHelperTest.cpp
        RGBColorTest.cpp
        StringTokenizerTest.cpp
        StringUtilsTest.cpp
        ToStringTest.cpp
        ValueTimeLineTest.cpp
        )
setTestProperties(testcommon utils_common utils_iodevices utils_sysframe)
