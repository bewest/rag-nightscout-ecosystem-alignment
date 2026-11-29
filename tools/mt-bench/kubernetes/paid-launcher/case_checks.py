"""Case-bound checks shared by the successor launch admission and scorer."""
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text())


def selected(manifest, name, attempt=1):
    cases = [c for c in manifest['cases'] if c['name'] == name]
    if len(cases) != 1 or type(attempt) is not int or not 1 <= attempt <= manifest['maxAttempts']:
        raise ValueError('CASE_OR_ATTEMPT_MISMATCH')
    # This successor supports the single-profile standard runner, not implicit overrides.
    if manifest['runner'] != 'standard' or len(cases[0]) != 1:
        raise ValueError('UNSUPPORTED_CASE_OVERRIDE')
    w = manifest['standard']['profile']['workload']
    point = w['pointId']
    viewers = w['logicalPollingClients']
    if not isinstance(point, str) or not point or type(viewers) is not int or viewers <= 0:
        raise ValueError('INVALID_POINT_OR_VIEWER_COUNT')
    case_id = f"{manifest['campaign']}-{name}-a{attempt}"
    return {'case': case_id, 'run': f'{case_id}-{point}-load', 'point': point,
            'viewers': viewers, 'loadSeconds': w['loadSeconds']}


def check_render(case, render):
    if render['verdict'] != 'PASS' or render['case'] != case['case']:
        raise ValueError('RENDER_IDENTITY_MISMATCH')
    if render['viewer']['sockets'] != case['viewers']:
        raise ValueError('RENDER_VIEWER_COUNT_MISMATCH')
    if case['point'] not in render['catchup'] or len(render['rates']) != 7:
        raise ValueError('RENDER_POINT_OR_RATES_MISMATCH')


def check_summary(case, summary, sockets):
    if summary['run'] != case['run']:
        raise ValueError('RUN_IDENTITY_MISMATCH')
    v = summary['viewerSetup']
    if v['requested'] != case['viewers'] or v['opened'] != case['viewers'] or v['initial']['connected'] != case['viewers'] or v['initial']['firstFrames'] != case['viewers'] or v['status'] != 'COMPLETE':
        raise ValueError('VIEWER_COUNT_OR_INITIAL_FRAMES_MISMATCH')
    if case['loadSeconds'] != 2400 or summary['first10m']['seconds'] != 600 or abs(summary['final30m']['seconds'] - 1800) > 1:
        raise ValueError('STEADY_WINDOW_MISMATCH')
    if sockets['run'] != case['run'] or sockets['plannedSocketSlots'] != case['viewers'] or sockets['observedSocketSlots'] != case['viewers']:
        raise ValueError('SOCKET_IDENTITY_OR_COUNT_MISMATCH')
    if sockets['finalSteadySeconds'] != 1800 or sockets['pairs']['expected'] != sockets['pairs']['matched'] or sockets['writesReachingEveryPlannedSocket'] != sockets['viewedWrites']:
        raise ValueError('ALL_SOCKET_DELIVERY_MISMATCH')


def check_timers(active_timer, armed, now, case_deadline_seconds):
    """Call immediately before each pool allocation and again before submission."""
    from datetime import datetime, timedelta
    if not active_timer('retire') or not active_timer('hardstop'):
        raise ValueError('RETIREMENT_TIMERS_NOT_ACTIVE')
    if now + timedelta(seconds=case_deadline_seconds + 300) >= datetime.fromisoformat(armed['retireAt']):
        raise ValueError('RETIREMENT_WINDOW_TOO_SHORT')
