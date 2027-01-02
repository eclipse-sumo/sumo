add_executable(testmicrosim
        MSEventControlTest.cpp
        MSCFModelTest.cpp
        MSCFModel_IDMTest.cpp
        MSCFModel_W99Test.cpp
        )
setTestProperties(testmicrosim ${sumo_exe_libs})
