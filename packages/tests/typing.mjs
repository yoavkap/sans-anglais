import { spawn } from 'node:child_process'; import { writeFileSync, mkdtempSync } from 'node:fs'; import { tmpdir } from 'node:os'
const [port, url, out] = process.argv.slice(2)
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(tmpdir() + '/tt-')}`, '--window-size=1300,700', 'about:blank'], { stdio: 'ignore' })
const wait = (ms) => new Promise((r) => setTimeout(r, ms))
try {
  let t; for (let i = 0; i < 60 && !t; i++) { await wait(200); try { t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type === 'page') } catch {} }
  const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r)); let id = 0; const w = new Map()
  ws.onmessage = (m) => { const d = JSON.parse(m.data); w.get(d.id)?.(d.result) }
  const send = (method, params = {}) => new Promise((r) => { w.set(++id, r); ws.send(JSON.stringify({ id, method, params })) })
  const ev = async (e) => (await send('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true })).result.value
  await send('Page.navigate', { url }); await wait(1500); await ev('document.fonts.ready.then(()=>1)')
  await ev(`window.T=document.querySelector('textarea');T.style.fieldSizing='content';T.style.width='auto';T.style.maxWidth='none';T.style.minWidth='0';T.style.position='fixed';T.style.top='0';T.style.left='0';T.style.justifySelf='start';T.style.animation='none';T.focus();1`)
  const width = () => ev('new Promise(r=>requestAnimationFrame(()=>r(T.getBoundingClientRect().width)))')
  let bad = 0
  for (const s of process.argv.slice(5).length ? process.argv.slice(5) : ["hello what's ", 'hello whats your name ', 'the black cat is sleeping ', "i don't eat the crust. ", "it's nice to see you ", 'where is the train station? ', 'all ', 'i am ', 'i am ready ', 'I am ready ', 'she has a big house ']) {
    await ev("T.value='';1"); 
    for (const c of s) { await send('Input.dispatchKeyEvent', { type: 'keyDown', text: c, key: c, unmodifiedText: c }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: c }); await width() }
    const typed = await width(); if (out && s.startsWith('i am ready')) writeFileSync(out, Buffer.from((await send('Page.captureScreenshot')).data, 'base64'))
    await ev("T.value='';1"); await width(); await ev(`T.value=${JSON.stringify(s)};1`); const whole = await width()
    if (Math.abs(typed - whole) > 0.6) bad++
    console.log(Math.abs(typed - whole) > 0.6 ? 'DIFFERENT' : 'same', JSON.stringify(s), typed.toFixed(1), whole.toFixed(1))
  }
  console.log(bad, 'differ'); process.exitCode = bad ? 1 : 0
  ws.close()
} finally { chrome.kill() }
