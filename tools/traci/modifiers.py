# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    modifiers.py
# @author  Josh
# @date    2026-12-07

from __future__ import absolute_import
from __future__ import print_function
import sys

from .exceptions import TraCIException
from .step import StepListener

_NON_NEGATIVE_ATTRS = frozenset((
    "Accel",
    "ApparentDecel",
    "BoardingDuration",
    "Decel",
    "EmergencyDecel",
    "Friction",
    "Height",
    "Impatience",
    "Imperfection",
    "Length",
    "Mass",
    "MaxSpeed",
    "MaxSpeedLat",
    "MinGap",
    "MinGapLat",
    "Scale",
    "Speed",
    "SpeedDeviation",
    "SpeedFactor",
    "Tau",
    "Width",
))

_STRICT_POSITIVE_GLOBAL_ATTRS = frozenset((
    "Height",
    "Length",
    "Mass",
    "Width",
))

_STRICT_POSITIVE_VTYPE_DOMAINS = frozenset((
    "person",
    "vehicle",
    "vehicletype",
))

_STRICT_POSITIVE_VTYPE_ATTRS = frozenset((
    "ActionStepLength",
    "Height",
    "Length",
    "Mass",
    "MaxSpeed",
    "SpeedFactor",
    "Width",
))

_DYNAMIC_DOMAINS = frozenset(("person", "vehicle"))
_MIN_POSITIVE = 1e-4
_TIME_EPS = 1e-9


class _NumericSpec(object):

    def __init__(self, factor, offset, maxVal, minVal, until):
        self.factor = factor
        self.offset = offset
        self.maxVal = maxVal
        self.minVal = minVal
        self.until = until

    def asDict(self):
        return {
            "factor": self.factor,
            "offset": self.offset,
            "maxVal": self.maxVal,
            "minVal": self.minVal,
            "until": self.until,
        }


class _SetSpec(object):

    def __init__(self, values, until):
        self.values = values
        self.until = until

    def asDict(self):
        return {
            "values": tuple(sorted(self.values)),
            "until": self.until,
        }


class _TargetState(object):

    def __init__(self, kind, baseline):
        self.kind = kind
        self.baseline = baseline
        self.effective = baseline
        self.modifiers = {}


class ModifierManager(StepListener):
    """Manage overlapping runtime TraCI modifications with automatic baseline restoration.

    Named modifiers stack deterministically on any TraCI object attribute that exposes
    matching ``get<Attr>`` and ``set<Attr>`` methods, and timed modifiers expire
    automatically after each ``simulationStep`` call.
    """

    def __init__(self, conn=None, autoRegister=True):
        self._explicitConn = conn
        self._boundConn = conn
        self._autoRegister = bool(autoRegister)
        self._registered = False
        self._targets = {}
        active = self._peekActiveConn()
        if active is not None:
            self._boundConn = active
            self._ensureRegistered(active)

    def _peekActiveConn(self):
        if self._explicitConn is not None:
            return self._explicitConn
        traci_mod = sys.modules.get("traci")
        if traci_mod is not None and hasattr(traci_mod, "isLoaded") and traci_mod.isLoaded():
            if not traci_mod.isLibsumo() and not traci_mod.isLibtraci():
                return traci_mod.getConnection()
            return traci_mod
        for mod_name in ("libsumo", "libtraci"):
            mod = sys.modules.get(mod_name)
            if mod is not None and hasattr(mod, "isLoaded") and mod.isLoaded():
                return mod
        return None

    def _getConn(self):
        if self._boundConn is not None:
            self._ensureRegistered(self._boundConn)
            return self._boundConn
        active = self._peekActiveConn()
        if active is not None:
            self._boundConn = active
            self._ensureRegistered(active)
            return active
        traci_mod = sys.modules.get("traci")
        if traci_mod is not None:
            return traci_mod
        import traci as traci_fallback
        return traci_fallback

    def _ensureRegistered(self, conn):
        if self._autoRegister and not self._registered and hasattr(conn, "addStepListener"):
            listener_id = conn.addStepListener(self)
            if listener_id is not None:
                self._registered = True

    @staticmethod
    def _normalizeAttr(attr):
        if not attr or not isinstance(attr, str):
            raise TraCIException("Attribute name must be a non-empty string.")
        return attr[0].upper() + attr[1:]

    @staticmethod
    def _getAccessors(conn, domain, suffix):
        domain_obj = getattr(conn, domain, None)
        if domain_obj is None:
            raise TraCIException("Unknown TraCI domain '%s'." % domain)
        getter = getattr(domain_obj, "get" + suffix, None)
        setter = getattr(domain_obj, "set" + suffix, None)
        if not callable(getter) or not callable(setter):
            raise TraCIException("Unsupported modifier target '%s.%s'." % (domain, suffix))
        return domain_obj, getter, setter

    @staticmethod
    def _excTypes(conn):
        conn_exc = getattr(conn, "TraCIException", TraCIException)
        if conn_exc is TraCIException:
            return (TraCIException,)
        return (TraCIException, conn_exc)

    def _resolveUntil(self, conn, duration, until):
        if duration is not None and duration < 0:
            raise TraCIException("Modifier duration must be non-negative.")
        exp_until = None if until is None else float(until)
        if duration is not None:
            dur_until = float(conn.simulation.getTime()) + float(duration)
            exp_until = dur_until if exp_until is None else min(exp_until, dur_until)
        return exp_until

    @staticmethod
    def _defaultFloor(domain, suffix):
        if suffix in _STRICT_POSITIVE_GLOBAL_ATTRS:
            return _MIN_POSITIVE
        if domain in _STRICT_POSITIVE_VTYPE_DOMAINS and suffix in _STRICT_POSITIVE_VTYPE_ATTRS:
            return _MIN_POSITIVE
        if suffix in _NON_NEGATIVE_ATTRS:
            return 0.0
        return None

    @classmethod
    def _computeNumeric(cls, domain, suffix, state):
        val = state.baseline
        for spec in state.modifiers.values():
            val *= spec.factor
        for spec in state.modifiers.values():
            val += spec.offset
        default_floor = cls._defaultFloor(domain, suffix)
        floors = [spec.minVal for spec in state.modifiers.values() if spec.minVal is not None]
        if default_floor is not None:
            floors.append(default_floor)
        if floors:
            val = max(val, max(floors))
        caps = [spec.maxVal for spec in state.modifiers.values() if spec.maxVal is not None]
        if caps:
            cap = min(caps)
            if default_floor is not None:
                cap = max(default_floor, cap)
            val = min(val, cap)
        return val

    @staticmethod
    def _computeSet(state):
        merged = set(state.baseline)
        for spec in state.modifiers.values():
            merged.update(spec.values)
        return tuple(sorted(merged))

    def _writeOrCleanupTarget(self, conn, key, state, allowMissingDynamic):
        domain, obj_id, suffix = key
        domain_obj, _, setter = self._getAccessors(conn, domain, suffix)
        if allowMissingDynamic and domain in _DYNAMIC_DOMAINS:
            try:
                active_ids = set(domain_obj.getIDList())
                if obj_id not in active_ids and domain == "vehicle" and hasattr(conn.simulation, "getPendingVehicles"):
                    active_ids.update(conn.simulation.getPendingVehicles())
            except self._excTypes(conn):
                active_ids = set()
            if obj_id not in active_ids:
                self._targets.pop(key, None)
                return None

        if state.modifiers:
            if state.kind == "numeric":
                effective = self._computeNumeric(domain, suffix, state)
                payload = effective
            else:
                effective = self._computeSet(state)
                payload = list(effective)
        else:
            effective = state.baseline
            payload = list(effective) if state.kind == "set" else effective
            del self._targets[key]

        setter(obj_id, payload)
        state.effective = effective
        return effective

    def apply(self, domain, objID, attr, modifierID, factor=1.0, offset=0.0,
              maxVal=None, minVal=None, duration=None, until=None):
        """Apply or update a named numeric modifier and return the stacked effective value."""
        if maxVal is not None and minVal is not None and float(minVal) > float(maxVal):
            raise TraCIException("minVal (%s) must not exceed maxVal (%s)." % (minVal, maxVal))
        conn = self._getConn()
        suffix = self._normalizeAttr(attr)
        _, getter, _ = self._getAccessors(conn, domain, suffix)
        exp_until = self._resolveUntil(conn, duration, until)
        key = (domain, objID, suffix)
        state = self._targets.get(key)
        if state is None:
            state = _TargetState("numeric", float(getter(objID)))
            self._targets[key] = state
        elif state.kind != "numeric":
            raise TraCIException("Target '%s.%s' on '%s' already uses set modifiers." % (domain, suffix, objID))

        state.modifiers[modifierID] = _NumericSpec(
            float(factor),
            float(offset),
            None if maxVal is None else float(maxVal),
            None if minVal is None else float(minVal),
            exp_until,
        )
        return self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=False)

    def disallow(self, domain, objID, modifierID, vClasses, duration=None, until=None):
        """Stack disallowed vehicle classes on a lane or edge while preserving baseline restrictions."""
        conn = self._getConn()
        suffix = "Disallowed"
        _, getter, _ = self._getAccessors(conn, domain, suffix)
        exp_until = self._resolveUntil(conn, duration, until)
        if isinstance(vClasses, str):
            class_set = frozenset(vClasses.split())
        else:
            class_set = frozenset(vClasses)
        key = (domain, objID, suffix)
        state = self._targets.get(key)
        if state is None:
            state = _TargetState("set", tuple(getter(objID)))
            self._targets[key] = state
        elif state.kind != "set":
            raise TraCIException("Target '%s.%s' on '%s' already uses numeric modifiers." % (domain, suffix, objID))

        state.modifiers[modifierID] = _SetSpec(class_set, exp_until)
        return self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=False)

    def remove(self, domain, objID, attr, modifierID):
        """Remove a single named modifier from ``(domain, objID, attr)`` and recompute or restore."""
        suffix = self._normalizeAttr(attr)
        key = (domain, objID, suffix)
        state = self._targets.get(key)
        if state is None or modifierID not in state.modifiers:
            return False
        del state.modifiers[modifierID]
        conn = self._getConn()
        self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)
        return True

    def removeModifier(self, modifierID):
        """Remove ``modifierID`` across all tracked targets and return the number of removed entries."""
        affected = [
            (key, state) for key, state in list(self._targets.items())
            if modifierID in state.modifiers
        ]
        if not affected:
            return 0
        conn = self._getConn()
        for key, state in affected:
            del state.modifiers[modifierID]
            self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)
        return len(affected)

    def clearTarget(self, domain, objID, attr=None):
        """Clear all modifiers on ``(domain, objID)`` (or one ``attr``) and restore baseline values."""
        suffix = None if attr is None else self._normalizeAttr(attr)
        matching = [
            (key, state) for key, state in list(self._targets.items())
            if key[0] == domain and key[1] == objID and (suffix is None or key[2] == suffix)
        ]
        if not matching:
            return 0
        conn = self._getConn()
        removed = 0
        for key, state in matching:
            removed += len(state.modifiers)
            state.modifiers.clear()
            self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)
        return removed

    def clear(self):
        """Clear all active modifiers across every target and restore unmodified baselines."""
        if not self._targets:
            return
        conn = self._getConn()
        for key, state in list(self._targets.items()):
            state.modifiers.clear()
            self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)

    def setBaseline(self, domain, objID, attr, baseline):
        """Update the stored baseline for ``(domain, objID, attr)`` and recompute if active."""
        suffix = self._normalizeAttr(attr)
        key = (domain, objID, suffix)
        state = self._targets.get(key)
        if state is None:
            kind = "set" if suffix == "Disallowed" else "numeric"
            norm_base = tuple(baseline) if kind == "set" else float(baseline)
            self._targets[key] = _TargetState(kind, norm_base)
            return norm_base
        state.baseline = tuple(baseline) if state.kind == "set" else float(baseline)
        if not state.modifiers:
            return state.baseline
        conn = self._getConn()
        return self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)

    def getBaseline(self, domain, objID, attr):
        """Return the captured unmodified baseline for ``(domain, objID, attr)``, or ``None``."""
        key = (domain, objID, self._normalizeAttr(attr))
        state = self._targets.get(key)
        return None if state is None else state.baseline

    def getEffective(self, domain, objID, attr):
        """Return the current effective value for ``(domain, objID, attr)``."""
        suffix = self._normalizeAttr(attr)
        key = (domain, objID, suffix)
        state = self._targets.get(key)
        if state is not None and state.modifiers:
            return state.effective
        conn = self._getConn()
        _, getter, _ = self._getAccessors(conn, domain, suffix)
        return getter(objID)

    def getModifiers(self, domain=None, objID=None, attr=None):
        """Return active modifier specifications filtered by optional ``domain``, ``objID``, and ``attr``."""
        suffix = None if attr is None else self._normalizeAttr(attr)
        if domain is not None and objID is not None and suffix is not None:
            state = self._targets.get((domain, objID, suffix))
            if state is None:
                return {}
            return {mid: spec.asDict() for mid, spec in state.modifiers.items()}
        result = {}
        for key, state in self._targets.items():
            if domain is not None and key[0] != domain:
                continue
            if objID is not None and key[1] != objID:
                continue
            if suffix is not None and key[2] != suffix:
                continue
            if state.modifiers:
                result[key] = {mid: spec.asDict() for mid, spec in state.modifiers.items()}
        return result

    def step(self, t=0):
        """Expire timed modifiers at the current simulation time after each simulation step."""
        if not self._targets:
            return True
        conn = self._getConn()
        now = float(conn.simulation.getTime())
        for key, state in list(self._targets.items()):
            expired = [
                mid for mid, spec in state.modifiers.items()
                if spec.until is not None and now >= spec.until - _TIME_EPS
            ]
            if expired:
                for mid in expired:
                    del state.modifiers[mid]
                self._writeOrCleanupTarget(conn, key, state, allowMissingDynamic=True)
        return True

    def cleanUp(self):
        """Reset registration and cached state when the step listener is removed."""
        self._registered = False
        if self._explicitConn is None:
            self._boundConn = None
        self._targets.clear()
