// Local WebGPU game and v2 rooms on one origin. delay=90 adds 180ms round trip.
// node scripts/web/test/race-proxy.mjs <listen> <game-port> <room-port> [delay] [drop-at-sec]
import http from 'node:http';
import net from 'node:net';
import { Transform } from 'node:stream';

const [listen, game, rooms, delay = 0, drop = 0] = process.argv.slice(2).map(Number);
if (![listen, game, rooms].every(port => Number.isInteger(port) && port > 1024 && port < 65536) ||
    !(delay >= 0 && delay <= 1000 && drop >= 0 && drop <= 300)) throw Error('Invalid local test configuration');
const host = '127.0.0.1';
const server = http.createServer((q, r) => {
  const port = q.url.startsWith('/api/') ? rooms : game;
  const up = http.request({ host, port, path: q.url, method: q.method, headers: q.headers, timeout: 120000 }, res => {
    r.writeHead(res.statusCode, res.headers);
    res.pipe(r);
  });
  up.on('error', () => { if (!r.headersSent) r.writeHead(502); r.end(); });
  up.on('timeout', () => up.destroy());
  q.pipe(up);
});
// Preserve packet order without accumulating a whole round-trip delay for every frame.
function jitter() {
  let last = 0, i = 0;
  return new Transform({
    transform(chunk, _, cb) {
      const due = Math.max(last, performance.now() + delay * (1 + .2 * Math.sin(++i * 7)));
      last = due;
      if (!delay) return cb(null, chunk);
      setTimeout(() => { if (!this.destroyed) this.push(chunk); }, Math.max(0, due - performance.now()));
      cb();
    }
  });
}
let first = true;
server.on('upgrade', (q, socket, head) => {
  if (!/^\/api\/rooms\/[1-9]\d{4}\/ws\?/.test(q.url)) return socket.destroy();
  const upstream = net.connect(rooms, host, () => {
    upstream.write('GET ' + q.url + ' HTTP/1.1\r\n' +
      Object.entries(q.headers).map(([k,v]) => k + ': ' + v).join('\r\n') + '\r\n\r\n');
    if (head.length) upstream.write(head);
    upstream.pipe(jitter()).pipe(socket);
    socket.pipe(jitter()).pipe(upstream);
    console.log(new Date().toISOString(), 'connected', q.url.split('?')[0], 'RTT added', 2 * delay);
  });
  const close = () => { socket.destroy(); upstream.destroy(); };
  for (const s of [socket, upstream]) { s.on('error', close); s.on('close', close); }
  if (first && drop) setTimeout(() => { console.log('dropping first client'); close(); }, drop * 1000).unref();
  first = false;
});
server.listen(listen, host);
