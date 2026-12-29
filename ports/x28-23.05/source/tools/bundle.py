"""Bundle the private styles with each LuCI view. Keep the unbundled tree SDK-ready."""
from pathlib import Path
import re
import sys
import json
from string import ascii_letters

root = Path(sys.argv[1])
view, = (root / 'view').glob('*.js')
code = view.read_text()
css = root / view.stem / 'layout.css'
if css.exists():
    # Keep the style id and one-time guard used by the unbundled view.
    start = re.search(r'''E\(["']link["'],''', code).start()
    end = code.index('}))', start) + 2
    assert 'layout.css' in code[start:end]
    sheet = css.read_text().strip()
    literal = json.dumps(sheet)
    # Share the repeated private selector. Rebuild once in the browser, never on the router.
    if view.stem == 'dvram-cleaner' and sheet.count('#dvram-cleaner') > 5 and '^' not in sheet:
        literal = json.dumps(sheet.replace('#dvram-cleaner', '^')) + '.replaceAll("^","#dvram-cleaner")'
    code = code[:start] + 'E("style",{id:"' + view.stem + '-style"},' + literal + ')' + code[end:]
    css.unlink()
    css.parent.rmdir()

# Shorten private classes and CSS variables in the JS and CSS together.
# Preserve dynamic states, route names, public ids and test hooks.
pattern = re.compile(r'\bdvram-(?:lite-[\w-]+|device|gauge|modal|time|reading|overview|toolbar|controls|card|shell|pair|stat(?:-primary)?|metrics|settings|field|tabs|facts|caption|swap|action-note|table|details|device-(?:metrics|heading)|resource-metrics|storage-grid|summary|empty|results|confirm-actions|status|info|notice|primary|value)(?![\w-])|--dv-[\w-]+')
prefix = {'dvram-cleaner': 'dvf', 'dvram-cleaner-lite': 'dvl', 'dvram-resources': 'dvr'}[view.stem]
names = {}
def short(match):
    key = match[0]
    if key not in names:
        names[key] = ('--' if key.startswith('--') else '') + prefix + ascii_letters[len(names)]
    return names[key]
view.write_text(pattern.sub(short, code))
