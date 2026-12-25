add_executable(testnetbuild NBHeightMapperTest.cpp  NBTrafficLightLogicContTest.cpp  NBTrafficLightLogicTest.cpp)
setTestProperties(testnetbuild netbuild ${GDAL_LIBRARY})
