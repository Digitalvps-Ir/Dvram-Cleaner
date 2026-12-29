# SPDX-License-Identifier: GPL-2.0-only
from tracker import parse, summary
def sample(t, free):
    return parse(f"{t}\nMemTotal: 1024\nMemFree: {free}\nMemAvailable: 600\nrpcd 12\nrpcd 4")
a=sample(100,50)
assert a['rpcd']==16
assert summary([a,sample(200,40),sample(10,55)])['readings']['MemFree']==[55]*4
assert summary([a,sample(200,40)])['readings']['MemFree']==[50,40,50,40]
try:
    sample(50,650)
except ValueError:
    pass
else:
    raise AssertionError('invalid sample accepted')
print('PASS tracker')
