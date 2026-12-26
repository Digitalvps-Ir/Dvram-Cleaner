const fs = require('fs');
const path = require('path');
const [modules, kind, input, output] = process.argv.slice(2);
const { minify } = require(path.join(modules, 'terser'));
const alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_';
const nthIdentifier = {get(n) { let name=''; do {name+=alphabet[n%alphabet.length];n=Math.floor(n/alphabet.length)-1;} while(n>=0);return name; }};
const options = kind === 'ucode'
 ? {compress:false,mangle:{toplevel:true,nth_identifier:nthIdentifier},format:{beautify:true,indent_level:0}}
 : {parse:{bare_returns:true},compress:{directives:false,toplevel:true,passes:3},mangle:{toplevel:true,properties:{regex:/^dashboard[A-Z]/}}};
minify(fs.readFileSync(input,'utf8'),options).then(r=>fs.writeFileSync(output,r.code)).catch(e=>{console.error(e);process.exitCode=1;});
