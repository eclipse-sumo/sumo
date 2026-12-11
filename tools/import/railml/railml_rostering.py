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

# @file    railml_rostering.py
# @author  Mark Colley
# @date    2026-12-11

"""Resolve railML 2.x circulation activities into scheduled train handoffs."""

import sys
from collections import defaultdict, namedtuple
from datetime import date, time

from sumolib.miscutils import parseTime
from sumolib.xml import parse


SECONDS_PER_DAY = 86400
STATIONARY_MISSIONS = {'standBy', 'cleaning', 'maintenance', 'preheating', 'refuel', 'outOfOrder'}
Activity = namedtuple('Activity', 'run begin end station preparation cleanup enter leave formation')
Handoff = namedtuple('Handoff', 'source target begin duration')


def seconds(value, day):
    """Translate railML clock time or SUMO time on the given day."""
    if not value:
        return None
    try:
        clock = time.fromisoformat(value[:-1] if value.endswith('Z') else value)
        relative = clock.hour * 3600 + clock.minute * 60 + clock.second + clock.microsecond / 1e6
    except ValueError:
        try:
            relative = parseTime(value)
        except (TypeError, ValueError):
            return None
    return day * SECONDS_PER_DAY + relative


def active_day(period_id, start, end, day, periods, date_match):
    if start and day.date() < date.fromisoformat(start[:10]):
        return False
    if end and day.date() > date.fromisoformat(end[:10]):
        return False
    return not period_id or (period_id in periods and date_match(periods[period_id], day))


def read_activities(rostering, block, day, parts, run_by_part, run_times, parse_duration):
    activities = []
    for sequence in sorted(block.blockPartSequence or [], key=lambda seq: int(seq.sequence)):
        refs = sequence.blockPartRef or []
        if len(refs) != 1 or refs[0].ref not in parts:
            # A parallel activity can involve separate train portions.
            activities.append(None)
            continue
        part = parts[refs[0].ref]
        part_day = day + int(sequence.dayOffset or 0)
        preparation = parse_duration(sequence.preProcessingTime or rostering.defaultPreProcessingTime) or 0
        cleanup = parse_duration(sequence.postProcessingTime or rostering.defaultPostProcessingTime) or 0
        begin = seconds(part.begin, part_day + int(part.beginDay or 0))
        end = seconds(part.end, part_day + int(part.endDay or 0))
        if part.trainPartRef:
            ownership = run_by_part.get((part_day, part.trainPartRef))
            if ownership is None or ownership[0] not in run_times:
                activities.append(None)
                continue
            run, enter, leave = ownership
            first, last = run_times[run]
            activities.append(Activity(run, max(first, begin if begin is not None else first),
                                       max(last, end if end is not None else last), None, preparation, cleanup,
                                       enter, leave, part.formationRef or rostering.formationRef))
        elif (part.mission in STATIONARY_MISSIONS and begin is not None and end is not None
              and begin <= end and (not part.startOcpRef or not part.endOcpRef or part.startOcpRef == part.endOcpRef)):
            station = part.startOcpRef or part.endOcpRef
            activities.append(Activity(None, begin, end, station, preparation, cleanup, False, False, None))
        else:
            activities.append(None)
    return activities


def block_handoffs(activities):
    previous = None
    idle = []
    for activity in activities:
        if activity is None:
            previous = None
            idle.clear()
        elif activity.run is None:
            idle.append(activity)
        else:
            if (previous and previous.run != activity.run and previous.leave and activity.enter
                    and (not previous.formation or not activity.formation or previous.formation == activity.formation)):
                stations = {task.station for task in idle if task.station}
                duration = (previous.cleanup + activity.preparation
                            + sum(task.end - task.begin + task.preparation + task.cleanup for task in idle))
                begin = max([previous.end, activity.begin] + [task.end for task in idle])
                if not idle or (previous.end <= idle[0].begin
                                and all(a.end <= b.begin for a, b in zip(idle, idle[1:]))):
                    yield Handoff(previous.run, activity.run, begin, duration), stations
            previous = activity
            idle.clear()


def read_handoffs(options, periods, run_by_part, run_times, date_match, parse_duration):
    """Yield candidate handoffs from consecutive blocks and circulating block references."""
    for infile in options.infile:
        for rostering in parse(infile, 'rostering', ignoreXmlns=True):
            parts = {part.id: part for container in rostering.blockParts or [] for part in container.blockPart or []}
            blocks = {block.id: block for container in rostering.blocks or [] for block in container.block or []}
            circulations = [c for container in rostering.circulations or [] for c in container.circulation or []]
            instances = defaultdict(list)
            if not circulations:
                # Blocks can describe a sequence on their own.
                for day in range(len(options.dates)):
                    for block in blocks.values():
                        if active_day(block.operatingPeriodRef, None, None, options.dates[day], periods, date_match):
                            activities = read_activities(
                                rostering, block, day, parts, run_by_part, run_times, parse_duration)
                            yield from block_handoffs(activities)
                continue

            for day_index, day in enumerate(options.dates):
                for circulation in circulations:
                    block = blocks.get(circulation.blockRef)
                    if block is None:
                        print("Warning: Unknown block '%s' in railML rostering." % circulation.blockRef,
                              file=sys.stderr)
                    elif (active_day(circulation.operatingPeriodRef, circulation.startDate, circulation.endDate,
                                     day, periods, date_match)
                          and active_day(block.operatingPeriodRef, None, None, day, periods, date_match)):
                        activities = read_activities(
                            rostering, block, day_index, parts, run_by_part, run_times, parse_duration)
                        if activities:
                            instances[block.id].append((day_index, circulation, activities))
                            yield from block_handoffs(activities)

            for block_id, block_instances in instances.items():
                for day_index, circulation, activities in block_instances:
                    if not circulation.nextBlockRef or activities[-1] is None:
                        continue
                    candidates = []
                    for target_day, target, next_activities in instances.get(circulation.nextBlockRef, ()):
                        first = next_activities[0]
                        if (target_day >= day_index and first is not None and first.begin >= activities[-1].end
                                and (target_day, target.blockRef) != (day_index, block_id)
                                and active_day(circulation.nextOperatingPeriodRef, None, None,
                                               options.dates[target_day], periods, date_match)):
                            candidates.append((first.begin, next_activities))
                    if candidates:
                        begin = min(first for first, _ in candidates)
                        next_activities = [items for first, items in candidates if first == begin]
                        if len(next_activities) == 1:
                            # Include stationary tasks at either end of the block boundary.
                            yield from block_handoffs(activities + next_activities[0])
