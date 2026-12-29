"""Offline regression for the privacy-preserving X28 log classifier."""
from pathlib import Path
import subprocess
source = Path(__file__).with_name('window.sh').read_text()
program = source.split("logread -f -l 1 | awk '")[1].split("'")[0]
lines = [
    'Command:AT+COPS?', '+COPS: test', 'OK', 'OK', 'FATAL Error in serail read:9',
    'Command:AT+CESQ', 'ERROR', 'FATAL Error in serail read:9',
    'Command:AT+CPMS?', '+COPS: wrong', 'OK',
    'ril_reponse_handler event RIL_NW_SIGNAL_IND', 'read_total_len invalided: -1',
    'read_total_len invalided: -1'
]
data = ''.join('Tue Dec 29 00:01:01 2026 daemon.info atcid[11]: '+x+'\n' for x in lines)
out = subprocess.check_output(['awk', program], input=data, text=True)
results = dict(field.split('=') for field in out.split())
for name in ['AT_OK','AT_error','AT_unresolved','serial_after_OK','serial_without_confirmed_OK',
             'after_signal','no_prior_indication']:
    assert results[name]=='1',out
assert 'wrong' not in out
print('PASS: duplicate OK, error, unrelated response, incomplete command and orphan RIL')
