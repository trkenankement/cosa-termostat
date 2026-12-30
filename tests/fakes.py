"""What several tests share: a stand-in for EntryRuntime, and one changed quarter hour of a program."""

from types import SimpleNamespace

from custom_components.cosa_termostat.protocol_core import protocol as p
from custom_components.cosa_termostat.shared_state import SharedState


class FakeRuntime(SharedState):
    """The same shared fields as EntryRuntime and nothing else."""

    def __init__(self, **fields):
        self.__dict__.update(fields)

    def snapshot(self):
        return None

    def device_clock(self):
        return None, None

    def refresh(self):
        pass


class FakeSnapshot(SimpleNamespace):
    """A state that a test may change field by field, with the rules of the real one."""

    mode, option, operation_mode = 'manual', 'home', 'heating'
    open_window_enabled, open_window_state = True, False
    rollback = rollback_at = program_preset = None
    off, window_open, interrupted = p.Snapshot.off, p.Snapshot.window_open, p.Snapshot.interrupted


def edit_slot(program, day, slot, profile):
    """The weekly program with another profile in one quarter hour."""
    rows = list(program.rows)
    rows[day] = rows[day][:slot] + p.PROFILE_CODES[profile] + rows[day][slot + 1 :]
    return p.WeeklyProgram(tuple(rows))
