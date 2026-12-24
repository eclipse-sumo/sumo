add_subdirectory(PHEMlight)

set(utils_emissions_STAT_SRCS
   CharacteristicMap.cpp
   CharacteristicMap.h
   EnergyParams.cpp
   EnergyParams.h
   HelpersEnergy.cpp
   HelpersEnergy.h
   HelpersHarmonoise.cpp
   HelpersHarmonoise.h
   HelpersHBEFA.cpp
   HelpersHBEFA.h
   HelpersHBEFA3.cpp
   HelpersHBEFA3.h
   HelpersHBEFA4.cpp
   HelpersHBEFA4.h
   HelpersMMPEVEM.cpp
   HelpersMMPEVEM.h
   HelpersPHEMlight.cpp
   HelpersPHEMlight.h
   HelpersPHEMlight5.cpp
   HelpersPHEMlight5.h
   PHEMCEP.h
   PHEMCEP.cpp
   PHEMCEPHandler.h
   PHEMCEPHandler.cpp
   PHEMConstants.h
   PollutantsInterface.h
   PollutantsInterface.cpp
)

add_library(utils_emissions STATIC ${utils_emissions_STAT_SRCS})
set_property(TARGET utils_emissions PROPERTY PROJECT_LABEL "z_utils_emissions")
target_link_libraries(utils_emissions PUBLIC utils_emissions_phemlight utils_emissions_phemlight5
                      utils_common utils_options utils_xml)
