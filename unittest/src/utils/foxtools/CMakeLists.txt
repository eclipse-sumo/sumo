add_executable(testfoxtools MFXWorkerThreadTest.cpp GUIOfflineDocumentationTest.cpp)
setTestProperties(testfoxtools utils_foxtools ${FOX_LIBRARY})
