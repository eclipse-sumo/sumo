/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
/// @file    XMLHelpers.cpp
/// @author  Eclipse SUMO contributors
/// @date    2026
///
// Helpers for writing commonly used XML attributes and elements
/****************************************************************************/
#include <config.h>

#include <utils/common/Parameterised.h>
#include <utils/common/iodevices/OutputDevice.h>
#include "XMLHelpers.h"


OutputDevice&
XMLHelpers::writeParams(OutputDevice& device, const Parameterised& params) {
    for (const auto& keyValue : params.getParametersMap()) {
        device.openTag(SUMO_TAG_PARAM);
        device.writeAttr(SUMO_ATTR_KEY, keyValue.first, false, true);
        device.writeAttr(SUMO_ATTR_VALUE, keyValue.second, false, true);
        device.closeTag();
    }
    return device;
}


OutputDevice&
XMLHelpers::writePermissions(OutputDevice& device, SVCPermissions permissions) {
    if (permissions == SVCAll || permissions == SVC_UNSPECIFIED) {
        device.writeOptionalAttr(SUMO_ATTR_ALLOW, "", true);
        device.writeOptionalAttr(SUMO_ATTR_DISALLOW, "", true);
        return device;
    }
    if (permissions == 0) {
        device.writeOptionalAttr(SUMO_ATTR_ALLOW, "", true);
        device.writeAttr(SUMO_ATTR_DISALLOW, "all");
        return device;
    }
    int num_allowed = 0;
    for (SVCPermissions mask = 1; mask <= SUMOVehicleClass_MAX; mask = mask << 1) {
        if ((mask & permissions) == mask) {
            ++num_allowed;
        }
    }
    const int numVClasses = getNumVehicleClasses();
    if (num_allowed <= (numVClasses - num_allowed) && num_allowed > 0) {
        device.writeAttr(SUMO_ATTR_ALLOW, getVehicleClassNames(permissions));
        device.writeOptionalAttr(SUMO_ATTR_DISALLOW, "", true);
    } else {
        device.writeOptionalAttr(SUMO_ATTR_ALLOW, "", true);
        device.writeAttr(SUMO_ATTR_DISALLOW, getVehicleClassNames(~permissions));
    }
    return device;
}


OutputDevice&
XMLHelpers::writePreferences(OutputDevice& device, SVCPermissions preferred) {
    return device.writeOptionalAttr(SUMO_ATTR_PREFER, getVehicleClassNames(preferred), preferred == SVCAll || preferred == 0);
}
