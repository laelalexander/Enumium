// Run history (Live view) replay for a project's .anatomy/events.jsonl.
//
// Logs reach 100 MB+ (single tool results run to 2 MB), and sending the whole file on every project switch is what
// left the screen blank for many seconds: the app read it all into memory and the browser then had to build tens of
// thousands of steps before anything showed. Here the log is streamed from disk a line at a time and only part of it
// is sent: the run's opening (the prompt and the first steps) and the most recent TAIL bytes, with a note in
// between. Oversized lines are shrunk (long strings cut). A "replay-start" event first tells the page how much is
// coming, so it can show real progress. Memory stays at about one line, whatever the log size.
// The same logic is in hub/console.js (the hub is deployed on its own, so it keeps its own copy).
'use strict';

const fs = require('fs');
const { StringDecoder } = require('string_decoder');

const HEAD = 256 * 1024;          // bytes from the start of the log (run-start, first phase)
const TAIL = 4 * 1024 * 1024;     // bytes from the end (latest work, run-end)
const LINE_MAX = 64 * 1024;       // longer lines are shrunk before sending
const STR_MAX = 4000;             // ... by cutting strings longer than this

function shrinkLine(line) {
  if (line.length <= LINE_MAX) return line;
  let ev; try { ev = JSON.parse(line); } catch { return null; }               // a cut or broken line: skip it
  const cut = v => typeof v === 'string' ? (v.length > STR_MAX ? v.slice(0, STR_MAX) + `\n… [${Math.round((v.length - STR_MAX) / 1024)} KB more in the full log]` : v)
    : Array.isArray(v) ? v.map(cut) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, cut(x)])) : v;
  const s = JSON.stringify(cut(ev));
  return s.length <= LINE_MAX * 4 ? s : null;                                 // still huge (many large strings): skip
}

// Send [start, end) of a file line by line as SSE "data:" frames, waiting for the socket to drain.
// skipFirst drops a partial first line when starting mid-file; stopAtEnd drops a partial last line.
async function sendRange(file, start, end, res, isClosed, { skipFirst = false, stopAtEnd = false } = {}) {
  if (end <= start) return;
  const rs = fs.createReadStream(file, { start, end: end - 1, highWaterMark: 256 * 1024 });
  let buf = '', first = skipFirst; const dec = new StringDecoder('utf8');
  const emit = async line => {
    if (first) { first = false; return; }
    if (!line.trim()) return;
    const s = shrinkLine(line); if (!s) return;
    if (!res.write(`data: ${s}\n\n`)) await new Promise(r => res.once('drain', r));
  };
  try {
    for await (const chunk of rs) {
      if (isClosed()) break;
      buf += dec.write(chunk);
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        await emit(line);
        if (isClosed()) break;
      }
      if (buf.length > 8 * 1024 * 1024) { buf = ''; first = true; }        // absurd line: drop it and resync at the next newline
    }
    if (!stopAtEnd && buf && !isClosed()) await emit(buf);
  } finally { rs.destroy(); }
}

// Replay the first `size` bytes of the log (callers snapshot the size so lines appended meanwhile are sent live).
async function replay(file, size, res, isClosed, where = 'the full log (.anatomy/events.jsonl)') {
  const sending = size <= HEAD + TAIL ? size : HEAD + TAIL;
  res.write(`data: ${JSON.stringify({ type: 'anatomy', kind: 'replay-start', bytes: sending, total: size })}\n\n`);
  if (!size) return;
  if (size <= HEAD + TAIL) return sendRange(file, 0, size, res, isClosed);
  await sendRange(file, 0, HEAD, res, isClosed, { stopAtEnd: true });
  if (isClosed()) return;
  const skipped = size - HEAD - TAIL;
  const note = { type: 'anatomy', kind: 'notice',
    text: `${(skipped / 1048576).toFixed(0)} MB of earlier run history is not shown here, to keep projects opening fast. The latest part follows. Everything is kept in ${where}.` };
  res.write(`data: ${JSON.stringify(note)}\n\n`);
  await sendRange(file, size - TAIL, size, res, isClosed, { skipFirst: true });
}

function sizeOf(file) { try { return fs.statSync(file).size; } catch { return 0; } }

module.exports = { replay, sizeOf, shrinkLine, HEAD, TAIL };
