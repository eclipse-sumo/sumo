add_subdirectory(V5)

set(utils_emissions_phemlight_STAT_SRCS
   CEP.cpp
   CEP.h
   CEPHandler.cpp
   CEPHandler.h
   Constants.cpp
   Constants.h
   Helpers.cpp
   Helpers.h
)

add_library(utils_emissions_phemlight STATIC ${utils_emissions_phemlight_STAT_SRCS})
set_property(TARGET utils_emissions_phemlight PROPERTY PROJECT_LABEL "z_utils_emissions_phemlight")
