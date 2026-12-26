add_executable(testmicrosim
        MSEventControlTest.cpp
        MSCFModelTest.cpp
        MSCFModel_IDMTest.cpp
        MSNetTest.cpp
        )
setTestProperties(testmicrosim ${sumo_exe_libs})
