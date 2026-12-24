/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2016-2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    PHEMlightTest.cpp
/// @author  Mark Colley
/// @date    2026-12-07
///
// Tests PHEMlight and PHEMlight5 helper and CEP classes
/****************************************************************************/
#include <config.h>

#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>
#include <gtest/gtest.h>
#include <utils/emissions/PHEMlight/CEP.h>
#include <utils/emissions/PHEMlight/CEPHandler.h>
#include <utils/emissions/PHEMlight/Constants.h>
#include <utils/emissions/PHEMlight/Helpers.h>
#include <utils/emissions/PHEMlight/V5/CEP.h>
#include <utils/emissions/PHEMlight/V5/CEPHandler.h>
#include <utils/emissions/PHEMlight/V5/Constants.h>
#include <utils/emissions/PHEMlight/V5/Correction.h>
#include <utils/emissions/PHEMlight/V5/Helpers.h>


namespace {

std::string findDataDir(const std::string& subdir) {
    std::vector<std::string> candidates;
    const char* sumoHome = std::getenv("SUMO_HOME");
    if (sumoHome != nullptr) {
        candidates.push_back(std::string(sumoHome) + "/data/emissions/" + subdir + "/");
    }
    candidates.push_back("data/emissions/" + subdir + "/");
    candidates.push_back("../data/emissions/" + subdir + "/");
    candidates.push_back("../../data/emissions/" + subdir + "/");
    for (const std::string& dir : candidates) {
        std::ifstream probe((dir + (subdir == "PHEMlight5" ? "PC_EU4_G.PHEMLight.veh" : "PC_G_EU4.PHEMLight.veh")).c_str());
        if (probe.good()) {
            return dir;
        }
    }
    return "";
}

} // namespace


TEST(PHEMlightTest, test_v4_helpers_classes) {
    PHEMlightdll::Helpers helper;
    helper.setCommentPrefix("c");
    helper.setPHEMDataV("V4");
    EXPECT_EQ("c", helper.getCommentPrefix());
    EXPECT_EQ("V4", helper.getPHEMDataV());

    EXPECT_TRUE(helper.setclass("PC_G_EU4"));
    EXPECT_EQ("PC", helper.getvClass());
    EXPECT_EQ("G", helper.gettClass());
    EXPECT_EQ("EU4", helper.geteClass());
    EXPECT_EQ("", helper.getsClass());
    EXPECT_EQ("PC_G_EU4", helper.getgClass());
    EXPECT_DOUBLE_EQ(PHEMlightdll::Constants::DRIVE_TRAIN_EFFICIENCY_All, PHEMlightdll::Constants::getDRIVE_TRAIN_EFFICIENCY());

    EXPECT_TRUE(helper.setclass("PC_D_EU5_HEV"));
    EXPECT_EQ("D_HEV", helper.gettClass());
    EXPECT_EQ("EU5", helper.geteClass());

    EXPECT_TRUE(helper.setclass("PC_G_EU6_HEV"));
    EXPECT_EQ("G_HEV", helper.gettClass());

    EXPECT_TRUE(helper.setclass("PC_CNG_EU6"));
    EXPECT_EQ("CNG", helper.gettClass());

    EXPECT_TRUE(helper.setclass("PC_BEV"));
    EXPECT_EQ("BEV", helper.gettClass());
    EXPECT_EQ("", helper.geteClass());

    EXPECT_TRUE(helper.setclass("LCV_D_EU5_I"));
    EXPECT_EQ("LCV", helper.getvClass());
    EXPECT_EQ("I", helper.getsClass());
    EXPECT_TRUE(helper.setclass("LCV_G_EU6_II"));
    EXPECT_EQ("II", helper.getsClass());
    EXPECT_TRUE(helper.setclass("LCV_D_EU6_III"));
    EXPECT_EQ("III", helper.getsClass());

    EXPECT_TRUE(helper.setclass("HDV_RT_D_EU6_I"));
    EXPECT_EQ("HDV_RT", helper.getvClass());
    EXPECT_EQ("I", helper.getsClass());
    EXPECT_TRUE(helper.setclass("HDV_RT_D_EU5_II"));
    EXPECT_EQ("II", helper.getsClass());

    EXPECT_TRUE(helper.setclass("HDV_TT_D_EU6"));
    EXPECT_EQ("HDV_TT", helper.getvClass());
    EXPECT_TRUE(helper.setclass("HDV_CO_D_EU5"));
    EXPECT_EQ("HDV_CO", helper.getvClass());
    EXPECT_TRUE(helper.setclass("HDV_CB_D_EU6"));
    EXPECT_EQ("HDV_CB", helper.getvClass());
    EXPECT_DOUBLE_EQ(PHEMlightdll::Constants::DRIVE_TRAIN_EFFICIENCY_CB, PHEMlightdll::Constants::getDRIVE_TRAIN_EFFICIENCY());

    EXPECT_TRUE(helper.setclass("MC_2S_G_EU3"));
    EXPECT_EQ("MC_2S", helper.getvClass());
    EXPECT_TRUE(helper.setclass("MC_4S_G_EU4"));
    EXPECT_EQ("MC_4S", helper.getvClass());
    EXPECT_TRUE(helper.setclass("MOP_G_EU2"));
    EXPECT_EQ("MOP", helper.getvClass());

    EXPECT_TRUE(helper.setclass("C:\\vehicles\\PC_G_EU4.PHEMLight.veh"));
    EXPECT_EQ("PC_G_EU4", helper.getgClass());

    EXPECT_FALSE(helper.setclass("UNKNOWN_G_EU4"));
    EXPECT_NE("", helper.getErrMsg());
    EXPECT_FALSE(helper.setclass("PC_G"));
    EXPECT_FALSE(helper.setclass("PC_H2_EU6"));
    EXPECT_FALSE(helper.setclass("HDV_RT_D_EU6"));
}


TEST(PHEMlightTest, test_v5_helpers_classes) {
    PHEMlightdllV5::Helpers helper;
    helper.setCommentPrefix("c");
    helper.setPHEMDataV("V5");
    EXPECT_EQ("c", helper.getCommentPrefix());
    EXPECT_EQ("V5", helper.getPHEMDataV());

    EXPECT_TRUE(helper.setclass("PC_EU4_G"));
    EXPECT_EQ("PC", helper.getvClass());
    EXPECT_EQ("G", helper.getpClass());
    EXPECT_EQ("EU4", helper.geteClass());
    EXPECT_EQ("", helper.getsClass());
    EXPECT_EQ("", helper.getuClass());
    EXPECT_EQ("PC_EU4_G", helper.getgClass());

    EXPECT_TRUE(helper.setclass("PC_EU6c_D_HEV"));
    EXPECT_EQ("D", helper.getpClass());
    EXPECT_EQ("EU6c", helper.geteClass());
    EXPECT_EQ("HEV", helper.getuClass());

    EXPECT_TRUE(helper.setclass("PC_EU6d_G_SU"));
    EXPECT_EQ("SU", helper.getuClass());

    EXPECT_TRUE(helper.setclass("PC_EU5_CNG"));
    EXPECT_EQ("CNG", helper.getpClass());
    EXPECT_TRUE(helper.setclass("PC_EU5_LPG"));
    EXPECT_EQ("LPG", helper.getpClass());
    EXPECT_TRUE(helper.setclass("PC_BEV"));
    EXPECT_EQ("BEV", helper.getpClass());
    EXPECT_EQ("", helper.geteClass());

    EXPECT_TRUE(helper.setclass("LCV_EU5_D_I"));
    EXPECT_EQ("LCV", helper.getvClass());
    EXPECT_EQ("I", helper.getsClass());
    EXPECT_TRUE(helper.setclass("LCV_EU6_G_II"));
    EXPECT_EQ("II", helper.getsClass());
    EXPECT_TRUE(helper.setclass("LCV_EU6_D_III"));
    EXPECT_EQ("III", helper.getsClass());

    EXPECT_TRUE(helper.setclass("RT_EU6_D_I"));
    EXPECT_EQ("RT", helper.getvClass());
    EXPECT_EQ("I", helper.getsClass());
    EXPECT_TRUE(helper.setclass("RT_EU5_D_II"));
    EXPECT_EQ("II", helper.getsClass());

    EXPECT_TRUE(helper.setclass("TT_EU6_D"));
    EXPECT_EQ("TT", helper.getvClass());
    EXPECT_TRUE(helper.setclass("CO_EU5_D"));
    EXPECT_EQ("CO", helper.getvClass());
    EXPECT_TRUE(helper.setclass("CB_EU6_D_Midi"));
    EXPECT_EQ("CB", helper.getvClass());
    EXPECT_EQ("Midi", helper.getsClass());
    EXPECT_TRUE(helper.setclass("CB_EU6_D_Heavy"));
    EXPECT_EQ("Heavy", helper.getsClass());
    EXPECT_TRUE(helper.setclass("CB_EU4_D"));
    EXPECT_EQ("", helper.getsClass());

    EXPECT_TRUE(helper.setclass("MC_2S_EU3_G"));
    EXPECT_EQ("MC_2S", helper.getvClass());
    EXPECT_TRUE(helper.setclass("MC_4S_EU4_G"));
    EXPECT_EQ("MC_4S", helper.getvClass());
    EXPECT_TRUE(helper.setclass("MC_EU4_G"));
    EXPECT_EQ("MC", helper.getvClass());
    EXPECT_TRUE(helper.setclass("MOP_EU2_G"));
    EXPECT_EQ("MOP", helper.getvClass());

    EXPECT_TRUE(helper.setclass("C:\\vehicles\\PC_EU4_G.PHEMLight.veh"));
    EXPECT_EQ("PC_EU4_G", helper.getgClass());

    EXPECT_FALSE(helper.setclass("UNKNOWN_EU4_G"));
    EXPECT_NE("", helper.getErrMsg());
    EXPECT_FALSE(helper.setclass("PC_G"));
    EXPECT_FALSE(helper.setclass("PC_EU6_H2"));
    EXPECT_FALSE(helper.setclass("RT_EU6_D"));
}


TEST(PHEMlightTest, test_v4_cep_loading_and_computation) {
    PHEMlightdll::Helpers helper;
    helper.setCommentPrefix("c");
    helper.setPHEMDataV("V4");
    ASSERT_TRUE(helper.setclass("PC_G_EU4"));

    PHEMlightdll::CEPHandler handler;
    EXPECT_FALSE(handler.GetCEP(std::vector<std::string> {"/nonexistent_phemlight_path/"}, &helper));
    EXPECT_NE("", helper.getErrMsg());

    const std::string dataDir = findDataDir("PHEMlight");
    if (!dataDir.empty()) {
        helper.setErrMsg("");
        ASSERT_TRUE(handler.GetCEP(std::vector<std::string> {dataDir}, &helper)) << helper.getErrMsg();
        ASSERT_EQ(1u, handler.getCEPS().count("PC_G_EU4"));
        PHEMlightdll::CEP* cep = handler.getCEPS().find("PC_G_EU4")->second;
        ASSERT_NE(nullptr, cep);
        EXPECT_FALSE(cep->getHeavyVehicle());
        EXPECT_EQ("G", cep->getFuelType());
        EXPECT_GT(cep->getRatedPower(), 0.);
        const double power = cep->CalcPower(15.0, 0.5, 0.0);
        EXPECT_GT(power, 0.);
        const double fc = cep->GetEmission("FC", power, 15.0, &helper);
        EXPECT_GT(fc, 0.);
        const double co = cep->GetEmission("CO", power, 15.0, &helper);
        const double hc = cep->GetEmission("HC", power, 15.0, &helper);
        EXPECT_GT(cep->GetCO2Emission(fc, co, hc, &helper), 0.);
        EXPECT_LT(cep->GetDecelCoast(15.0, 0.0, 0.0), 0.);
        EXPECT_GT(cep->GetRotationalCoeffecient(15.0), 0.);
        EXPECT_GT(cep->GetMaxAccel(10.0, 0.0), 0.);
        delete cep;
    }
}


TEST(PHEMlightTest, test_v5_cep_and_correction) {
    PHEMlightdllV5::Correction corr(std::vector<std::string> {"/nonexistent_phemlight5_path/"});
    EXPECT_FALSE(corr.getUseDet());
    EXPECT_FALSE(corr.getUseTNOx());
    corr.setUseDet(true);
    corr.setYear(2025);
    corr.setVehMileage(50000.0);
    corr.setUseTNOx(true);
    corr.setAmbTemp(5.0);
    corr.setTNOxFactor(1.1);
    EXPECT_EQ(true, corr.getUseDet());
    EXPECT_EQ(2025, corr.getYear());
    EXPECT_DOUBLE_EQ(50000.0, corr.getVehMileage());
    EXPECT_EQ(true, corr.getUseTNOx());
    EXPECT_DOUBLE_EQ(5.0, corr.getAmbTemp());
    EXPECT_DOUBLE_EQ(1.1, corr.getTNOxFactor());

    std::string err;
    EXPECT_FALSE(corr.ReadDet(err));
    EXPECT_NE("", err);
    err.clear();
    EXPECT_FALSE(corr.ReadTNOx(err));
    EXPECT_NE("", err);

    PHEMlightdllV5::Helpers helper;
    helper.setCommentPrefix("c");
    helper.setPHEMDataV("V5");
    ASSERT_TRUE(helper.setclass("PC_EU4_G"));

    PHEMlightdllV5::CEPHandler handler;
    std::vector<std::string> missingPaths{"/nonexistent_phemlight5_path/"};
    EXPECT_FALSE(handler.GetCEP(missingPaths, &helper, nullptr));
    EXPECT_NE("", helper.getErrMsg());

    const std::string dataDir = findDataDir("PHEMlight5");
    if (!dataDir.empty()) {
        helper.setErrMsg("");
        std::vector<std::string> validPaths{dataDir};
        ASSERT_TRUE(handler.GetCEP(validPaths, &helper, nullptr)) << helper.getErrMsg();
        ASSERT_EQ(1u, handler.getCEPS().count("PC_EU4_G"));
        PHEMlightdllV5::CEP* cep = handler.getCEPS().find("PC_EU4_G")->second;
        ASSERT_NE(nullptr, cep);
        EXPECT_FALSE(cep->getHeavyVehicle());
        EXPECT_EQ("G", cep->getFuelType());
        EXPECT_GT(cep->getRatedPower(), 0.);
        EXPECT_GT(cep->getVehicleMass(), 0.);
        const double ratedPower = cep->getRatedPower();
        const double drivingPower = cep->CalcEngPower(15.0, ratedPower);
        const double fc = cep->GetEmission("FC", 20.0, 15.0, &helper, drivingPower, ratedPower);
        EXPECT_GT(fc, 0.);
        const double co = cep->GetEmission("CO", 20.0, 15.0, &helper, drivingPower, ratedPower);
        const double hc = cep->GetEmission("HC", 20.0, 15.0, &helper, drivingPower, ratedPower);
        EXPECT_GT(cep->GetCO2Emission(fc, co, hc, &helper), 0.);
        EXPECT_GT(cep->GetRotationalCoeffecient(15.0), 0.);
        EXPECT_GT(cep->GetPMaxNorm(15.0), 0.);
        delete cep;
    }
}
