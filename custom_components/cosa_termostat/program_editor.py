"""Private weekly editor data contract, independent of Home Assistant imports."""

from __future__ import annotations

import re
from .protocol_core import protocol as p
from .protocol_core.runtime import Unavailable


def _lock_reason(controller, snap):
    """Why the program is read-only; the panel has a text for each."""
    if not controller.writable:
        return 'pending'
    if snap.window_open:
        return 'window'
    if snap.mode == 'turbo':
        return 'mode'
    if snap.mode == 'ventilation' or snap.rollback or snap.rollback_at:
        return 'ventilation'
    if snap.off:
        return 'off'
    if snap.mode not in p.NORMAL_MODES:
        return 'mode'
    if snap.program_preset is not None:
        return 'preset'
    if set(snap.program.encode().replace(',', '')) - set(p.CODE_PROFILES):
        return 'unknown_code'
    return None


def program_view(runtime):
    snap = runtime.snapshot()
    if snap is None:
        return {'available': False, 'simulation': runtime.simulation, 'editable': False}
    controller = runtime.controller
    lock = _lock_reason(controller, snap)
    return {
        'available': True,
        'simulation': runtime.simulation,
        'editable': lock is None,
        'lock_reason': lock,
        'revision': controller.control_revision(),
        'program_revision': controller.program_revision(),
        'rows': list(snap.program.rows),
        'profiles': dict(snap.profiles),
        'mode': snap.mode,
    }


async def apply_draft(runtime, revision, rows):
    if runtime.closed:
        raise Unavailable('entry unloaded')
    if not isinstance(revision, str) or re.fullmatch(r'[0-9a-f]{64}', revision) is None:
        raise ValueError('invalid revision')
    try:
        return await runtime.controller.apply_program_draft(revision, rows)
    finally:
        runtime.refresh()
