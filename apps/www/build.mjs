import { cpSync, rmSync, readFileSync, writeFileSync } from 'node:fs'; import { createHash } from 'node:crypto'
const here = new URL('.', import.meta.url).pathname, out = here + 'dist/', font = here + '../../packages/font/dist/'
rmSync(out, { recursive: true, force: true }); cpSync(here + 'src', out, { recursive: true })
for (const x of ['ttf', 'woff2']) cpSync(`${font}SansAnglais-Regular.${x}`, `${out}SansAnglais-Regular.${x}`)
const v = '?v=' + createHash('sha256').update(readFileSync(out + 'SansAnglais-Regular.woff2')).update(readFileSync(out + 'style.css')).digest('hex').slice(0, 8)
const edit = (f, pairs) => { let s = readFileSync(out + f, 'utf8'); for (const [a, b] of pairs) { if (!s.includes(a)) throw Error(`${f}: ${a}`); s = s.replace(a, b) } writeFileSync(out + f, s) }
edit('index.html', [['href="SansAnglais-Regular.woff2" as=', `href="SansAnglais-Regular.woff2${v}" as=`], ['href="style.css"', `href="style.css${v}"`], ['href="demo.css"', `href="demo.css${v}"`]])
edit('style.css', [['url(SansAnglais-Regular.woff2)', `url(SansAnglais-Regular.woff2${v})`]])
console.log('built', out, v)
