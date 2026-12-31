/**
 * One log line per rejected request: time, client address, method, path, status and whether a
 * token was sent. Never the token, the query string or the body.
 * Limited per minute, so a scanner cannot flood the log; the rest is counted.
 */
const MAX_PER_MINUTE = 20;
let windowStart = 0, written = 0, dropped = 0;

function isRejected(path, status) {
  return status === 401 || status === 403 || status === 429 || (path === '/token' && status === 400);
}

export function rejectLog() {
  return (req, res, next) => {
    const path = req.originalUrl.split('?')[0];   // sub-routers change req.path
    res.on('finish', () => {
      if (!isRejected(path, res.statusCode)) return;
      const now = Date.now();
      if (now - windowStart >= 60_000) {
        if (dropped) console.warn(`Rejected: ${dropped} more not logged (limit ${MAX_PER_MINUTE} per minute)`);
        windowStart = now; written = 0; dropped = 0;
      }
      if (written >= MAX_PER_MINUTE) { dropped++; return; }
      written++;
      console.warn(`Rejected: ${new Date(now).toISOString()} ip=${req.ip} ${req.method} ${JSON.stringify(path.slice(0, 100))} `
        + `status=${res.statusCode} token=${req.headers.authorization ? 'yes' : 'no'}`);
    });
    next();
  };
}
