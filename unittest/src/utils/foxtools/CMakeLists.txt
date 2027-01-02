add_executable(testfoxtools MFXUtilsTest.cpp MFXWorkerThreadTest.cpp)
setTestProperties(testfoxtools utils_foxtools ${FOX_LIBRARY})
