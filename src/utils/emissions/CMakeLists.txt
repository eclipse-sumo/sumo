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
   HelpersMOVES.cpp
   HelpersMOVES.h
   HelpersPHEMlight.cpp
   HelpersPHEMlight.h
   HelpersPHEMlight5.cpp
   HelpersPHEMlight5.h
   MOVESOpMode.cpp
   MOVESOpMode.h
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
target_link_libraries(utils_emissions PUBLIC foreign_phemlight foreign_phemlight_V5
                      utils_common utils_importio utils_options utils_xml)
