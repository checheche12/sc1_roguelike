"""Recover checked intermediate campaign layouts for stage-specific assertions."""
from pathlib import Path

from sc1.native_campaign import (
    base_defenses, build_all_campaigns as maps, corner_resource_layout, courtyard_resource_layout,
    ladder_resource_banks, mission_balance, settlement_terrain,
)


def layout_at(row, stage, *, output=None):
    """Undo only later stages with their own recorded input and output checks."""
    chk = maps.CHK(Path(row['output']).read_bytes() if output is None else output)
    ladder_resource_banks.undo(chk, row['ladder_resource_banks'])
    if stage == 'defenses':
        return chk

    base_defenses.undo(chk, row['base_defenses'])
    if row.get('settlement_terrain') or row['mission_id'] == 407:
        original = maps.CHK(Path(row['source']).read_bytes())
        if row.get('settlement_terrain'):
            for tag in settlement_terrain.TAGS:
                chk.setsection(tag, original.getsection(tag))
        if row['mission_id'] == 407:
            chk.setsection('TRIG', original.getsection('TRIG'))
    if stage == 'courtyard':
        return chk

    courtyard_resource_layout.undo(chk, row['courtyard_resource_layout'])
    if stage == 'balance':
        return chk
    mission_balance.undo(chk, row['mission_balance'])
    if stage == 'corners':
        return chk
    corner_resource_layout.undo(chk, row['corner_resource_layout'])
    if stage == 'resources':
        return chk
    raise ValueError('Unknown campaign layout stage '+stage)
