set(utils_emissions_phemlight5_STAT_SRCS
   CEP.cpp
   CEP.h
   CEPHandler.cpp
   CEPHandler.h
   Constants.cpp
   Constants.h
   Correction.cpp
   Correction.h
   Helpers.cpp
   Helpers.h
)

add_library(utils_emissions_phemlight5 STATIC ${utils_emissions_phemlight5_STAT_SRCS})
set_property(TARGET utils_emissions_phemlight5 PROPERTY PROJECT_LABEL "z_utils_emissions_phemlight5")
