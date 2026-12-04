add_executable(testmicrosim
        MSEventControlTest.cpp
        MSCFModelTest.cpp
        MSCFModel_IDMTest.cpp
        MSNetQuickReloadTest.cpp
        )
setTestProperties(testmicrosim ${sumo_exe_libs})
target_compile_definitions(testmicrosim PRIVATE
    SUMO_ROUTE_TEST_DIR="${CMAKE_SOURCE_DIR}/tests/sumo/basic/routes/parsing")
