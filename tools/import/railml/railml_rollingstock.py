# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    railml_rollingstock.py
# @author  Mark Colley
# @date    2026-12-11

"""Derive SUMO train types from railML 2.x formations."""

import math
import re

from sumolib.xml import parse, quoteattr


RAIL_TYPES = ('Freight', 'ICE1', 'ICE3', 'RB425', 'RB628', 'REDosto7',
              'NGT400', 'NGT400_16', 'MireoPlusB', 'MireoPlusH')
NORMALIZE_NAME = re.compile(r'[^a-z0-9]')
NAMED_MODELS = {NORMALIZE_NAME.sub('', model.lower()): model for model in RAIL_TYPES}


def positive(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) and result > 0 else None


def nonnegative_count(value, default=None):
    if value is None:
        return default
    try:
        count = int(value)
    except (TypeError, ValueError):
        return None
    return count if count >= 0 else None


def dimensions(element):
    if element is None:
        return {}
    # railML uses m, km/h, and metric tonnes for these fields.
    weight = positive(element.bruttoWeight) or positive(element.weight)
    if weight is None:
        tare = positive(element.tareWeight)
        if tare is not None:
            weight = tare + (positive(element.nettoWeight) or 0)
    length = positive(element.length)
    speed = positive(element.speed)
    return {key: value for key, value in (('length', length), ('maxSpeed', speed / 3.6 if speed else None),
                                          ('mass', weight * 1000 if weight else None))
            if value is not None}


def mean_decel(elements):
    values = [positive(item.meanDeceleration) for item in elements or []]
    return min((value for value in values if value is not None), default=None)


def vehicle_power(vehicle):
    if not vehicle.engine:
        if vehicle.wagon or nonnegative_count(vehicle.numberDrivenAxles) == 0:
            return 0., 0.
        return None
    ratings = {(positive(profile.power), positive(profile.maxTractEffort))
               for engine in vehicle.engine for profile in engine.propulsion or []}
    # Multiple profiles can be alternative electrical supplies or speed ranges.
    if len(ratings) == 1:
        power, traction = ratings.pop()
        if power is not None and traction is not None:
            return power / 1000, traction / 1000
    return None


def combined_power(ratings):
    if not ratings or None in ratings:
        return None
    powered = [(power, force) for power, force in ratings if force > 0]
    if not powered:
        return 0., 0.
    # One SUMO power/traction curve represents the sum only when all powered
    # units change from the force limit to the power limit at the same speed.
    changeover = powered[0][0] / powered[0][1]
    if all(math.isclose(power / force, changeover) for power, force in powered):
        total = sum(power for power, _ in powered), sum(force for _, force in powered)
        if all(math.isfinite(value) for value in total):
            return total
    return None


def combine(items):
    result = {}
    for field, aggregate in (('length', sum), ('maxSpeed', min), ('mass', sum), ('decel', min)):
        values = [item[field] for item in items if field in item]
        if values and (field == 'maxSpeed' or len(values) == len(items)):
            result[field] = aggregate(values)
    return result


def guess_rail_type(names, usage, speed):
    for name in names:
        if name:
            model = NAMED_MODELS.get(NORMALIZE_NAME.sub('', name.lower()))
            if model is not None:
                return model
    if usage in ('freight', 'goods'):
        return 'Freight'
    if speed is not None and speed >= 200 / 3.6:
        return 'ICE3'
    return 'RB425'


class RollingStock:
    def __init__(self, infiles):
        self.vehicles = {}
        self.formations = {}
        self.categories = {}
        self.category_usage = {}
        self.profiles = {}
        self.type_ids = {}
        self.used_ids = set()
        for infile in infiles:
            for element in parse(infile, ['formation', 'vehicle', 'category'], ignoreXmlns=True):
                if element.name == 'formation' and element.id:
                    self.formations[element.id] = element
                elif element.name == 'vehicle' and element.id:
                    self.vehicles[element.id] = element
                elif element.name == 'category' and element.id:
                    self.categories[element.id] = (element.attr_name or element.id).replace(' ', '_')
                    if element.trainUsage:
                        self.category_usage[element.id] = element.trainUsage

    def read_formation(self, ref):
        """Apply formation values over totals from its full vehicle order."""
        if ref in self.profiles:
            return self.profiles[ref]
        formation = self.formations.get(ref)
        if formation is None:
            return {}, None, ()
        attrs = []
        ratings = []
        names = [formation.attr_name, formation.id]
        order = getattr(formation, 'trainOrder', None) or []
        refs = [vehicle for train_order in order for vehicle in train_order.vehicleRef or []]
        for member in refs:
            count = nonnegative_count(member.vehicleCount, default=1)
            if count == 0:
                continue
            vehicle = self.vehicles.get(member.vehicleRef)
            if vehicle is None or count is None:
                # Retain a known speed bound from other members, but never
                # present their length, mass or power as the complete total.
                attrs.append({})
                ratings.append(None)
                continue
            values = dimensions(vehicle)
            for field in ('length', 'mass'):
                if field in values:
                    values[field] *= count
            attrs.append(values)
            power = vehicle_power(vehicle)
            ratings.append((power[0] * count, power[1] * count) if power is not None else None)
            names.extend((vehicle.attr_name, vehicle.id))
        values = combine(attrs)
        values.update(dimensions(formation))
        decel = mean_decel(formation.trainBrakes)
        if decel is not None:
            values['decel'] = decel
        self.profiles[ref] = values, combined_power(ratings), names
        return self.profiles[ref]

    def train_type(self, output, default, train, parts):
        for section in sorted(train.trainPartSequence, key=lambda seq: int(seq.sequence)):
            active = [parts[ref.ref] for ref in section.trainPartRef if parts[ref.ref].dateOK]
            if active:
                break
        else:
            return default

        # A SUMO vehicle starts with the formation of its first active section.
        formations = [part.formationTT[0] if part.formationTT else None for part in active]
        if not any(formations):
            return default
        category = section.categoryRef or next((part.categoryRef for part in active if part.categoryRef), None)
        base = self.categories.get(category, default)
        labels = []
        values = []
        ratings = []
        names = []
        component_names = []
        for timetable in formations:
            ref = timetable.formationRef if timetable is not None else None
            attrs, power, formation_names = self.read_formation(ref)
            values.append(dict(attrs, **dimensions(timetable)))
            ratings.append(power)
            names.extend(formation_names[:2])
            component_names.extend(formation_names[2:])
            labels.append(ref or 'formationTT')
        attrs = combine(values)
        power = combined_power(ratings)
        if power and power[0] > 0:
            attrs.update(maxPower=power[0], maxTraction=power[1])
        decel = mean_decel(section.brakeUsage)
        if decel is not None:
            attrs['decel'] = decel
        attrs = {field: value for field, value in attrs.items() if positive(value) is not None}
        if not attrs:
            return default

        usage = self.category_usage.get(category)
        model = guess_rail_type(names + component_names + [base], usage, attrs.get('maxSpeed'))
        key = base, tuple(labels), model, tuple(sorted(attrs.items()))
        if key not in self.type_ids:
            stem = re.sub(r'[^a-zA-Z0-9_.-]+', '_', '_'.join([base] + labels))
            name = stem
            suffix = 2
            while name in self.used_ids:
                name = '%s_%s' % (stem, suffix)
                suffix += 1
            self.type_ids[key] = name
            self.used_ids.add(name)
            properties = ''.join(' %s="%.12g"' % (field, val) for field, val in attrs.items())
            output.write('    <vType id=%s vClass="rail" carFollowModel="Rail" trainType="%s"%s/>\n'
                         % (quoteattr(name), model, properties))
        return self.type_ids[key]
