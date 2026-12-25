/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2004-2026 German Aerospace Center (DLR) and others.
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
/// @file    SUMOPolygon.cpp
/// @author  Daniel Krajzewicz
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Jun 2004
///
// A 2D-polygon
/****************************************************************************/
#include <config.h>

#include <utils/common/iodevices/OutputDevice.h>
#include <utils/common/FileHelpers.h>
#include <utils/common/StringUtils.h>
#include <utils/sysframe/GeoConvHelper.h>
#include <utils/sysframe/XMLHelpers.h>

#include "SUMOPolygon.h"

// ===========================================================================
// member definitions
// ===========================================================================

SUMOPolygon::SUMOPolygon(const std::string& id, const std::string& type, const RGBColor& color,
                         const PositionVector& shape, const bool geo, const bool fill, const double lineWidth,
                         const double layer, const double angle, const std::string& imgFile, const std::string& name,
                         const double height, const Parameterised::Map& parameters) :
    Shape(id, type, color, layer, angle, imgFile, name),
    Parameterised(parameters),
    myShape(shape),
    myGEO(geo),
    myFill(fill),
    myLineWidth(lineWidth),
    myHeight(height) {
}


SUMOPolygon::~SUMOPolygon() {}


const PositionVector&
SUMOPolygon::getShape() const {
    return myShape;
}


PositionVector&
SUMOPolygon::getShapeRef() {
    return myShape;
}


const std::vector<PositionVector>&
SUMOPolygon::getHoles() const {
    return myHoles;
}


bool
SUMOPolygon::getFill() const {
    return myFill;
}


double
SUMOPolygon::getLineWidth() const {
    return myLineWidth;
}


double
SUMOPolygon::getHeight() const {
    return myHeight;
}


void
SUMOPolygon::setFill(bool fill) {
    myFill = fill;
}


void
SUMOPolygon::setLineWidth(double lineWidth) {
    myLineWidth = lineWidth;
}


void
SUMOPolygon::setHeight(double height) {
    myHeight = height;
}


void
SUMOPolygon::setShape(const PositionVector& shape) {
    myShape = shape;
}

void
SUMOPolygon::setHoles(const std::vector<PositionVector>& holes) {
    myHoles = holes;
}


void
SUMOPolygon::writeXML(OutputDevice& out, bool geo) const {
    out.openTag(SUMO_TAG_POLY);
    out.writeAttr(SUMO_ATTR_ID, StringUtils::escapeXML(getID()));
    if (getShapeType().size() > 0) {
        out.writeAttr(SUMO_ATTR_TYPE, StringUtils::escapeXML(getShapeType()));
    }
    out.writeAttr(SUMO_ATTR_COLOR, getShapeColor());
    out.writeAttr(SUMO_ATTR_FILL,  getFill());
    if (getLineWidth() != Shape::DEFAULT_LINEWIDTH) {
        out.writeAttr(SUMO_ATTR_LINEWIDTH, getLineWidth());
    }
    if (getHeight() != Shape::DEFAULT_HEIGHT) {
        out.writeAttr(SUMO_ATTR_HEIGHT, getHeight());
    }
    out.writeAttr(SUMO_ATTR_LAYER, getShapeLayer());
    if (!getShapeName().empty()) {
        out.writeAttr(SUMO_ATTR_NAME, getShapeName());
    }
    PositionVector shape = getShape();
    if (geo) {
        out.writeAttr(SUMO_ATTR_GEO, true);
        for (int i = 0; i < (int) shape.size(); i++) {
            GeoConvHelper::getFinal().cartesian2geo(shape[i]);
        }
    }
    out.setPrecision(gPrecisionGeo);
    out.writeAttr(SUMO_ATTR_SHAPE, shape);
    out.setPrecision();
    if (getShapeNaviDegree() != Shape::DEFAULT_ANGLE) {
        out.writeAttr(SUMO_ATTR_ANGLE, getShapeNaviDegree());
    }
    if (getShapeImgFile() != Shape::DEFAULT_IMG_FILE) {
        out.writeAttr(SUMO_ATTR_IMGFILE, getShapeImgFile());
    }
    XMLHelpers::writeParams(out, *this);
    out.closeTag();
}

/****************************************************************************/
