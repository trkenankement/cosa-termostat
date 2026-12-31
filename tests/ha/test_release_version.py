"""Release metadata is compatible with the Home Assistant version parser."""

import json
from pathlib import Path

from awesomeversion import AwesomeVersion


def test_calver_and_beta_order():
    root = Path(__file__).resolve().parents[2]
    manifest = json.loads((root / 'custom_components/cosa_termostat/manifest.json').read_text('utf-8'))
    stable = AwesomeVersion(manifest['version'])
    beta = AwesomeVersion(f'{stable}.0b42')
    assert stable.valid and not stable.beta
    assert beta.valid and beta.beta
    assert beta < stable
    assert stable > AwesomeVersion('2026.15')
    assert AwesomeVersion('2027.02') > AwesomeVersion('2027.01')
