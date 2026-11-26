/**
 * PostgreSQL-backed model for mcp-oauth-server.
 *
 * Same interface as mcp-oauth-server's MemoryOAuthServerModel, but clients,
 * authorization codes and tokens survive container restarts. Token objects are
 * stored as JSONB; `expiresAt` is a Date in the library and is revived on read.
 */

const CLEANUP_INTERVAL_MS = 60 * 60 * 1000; // purge expired rows at most hourly

function revive(data) {
  if (!data) return undefined;
  if (data.expiresAt) data.expiresAt = new Date(data.expiresAt);
  return data;
}

export class PgOAuthServerModel {
  constructor(pool) {
    this.pool = pool;
    this.lastCleanup = 0;
  }

  async #cleanup() {
    const now = Date.now();
    if (now - this.lastCleanup < CLEANUP_INTERVAL_MS) return;
    this.lastCleanup = now;
    await this.pool.query('DELETE FROM oauth_tokens WHERE expires_at < now()');
  }

  async #save(kind, token, data) {
    await this.#cleanup();
    await this.pool.query(
      `INSERT INTO oauth_tokens (token, kind, data, expires_at) VALUES ($1, $2, $3, $4)
       ON CONFLICT (token) DO UPDATE SET kind = EXCLUDED.kind, data = EXCLUDED.data, expires_at = EXCLUDED.expires_at`,
      [token, kind, JSON.stringify(data), data.expiresAt]
    );
  }

  async #get(kind, token) {
    const { rows } = await this.pool.query(
      'SELECT data FROM oauth_tokens WHERE token = $1 AND kind = $2',
      [token, kind]
    );
    return revive(rows[0]?.data);
  }

  async #delete(kind, token) {
    await this.pool.query('DELETE FROM oauth_tokens WHERE token = $1 AND kind = $2', [token, kind]);
  }

  // -- authorization codes -------------------------------------------------
  async saveAuthorizationCode(params) {
    await this.#save('code', params.authorizationCode, params);
  }
  async getAuthorizationCode(code) {
    return this.#get('code', code);
  }
  async revokeAuthorizationCode(code) {
    await this.#delete('code', code);
  }

  // -- access tokens -------------------------------------------------------
  async saveAccessToken(token) {
    await this.#save('access', token.token, token);
  }
  async getAccessToken(token) {
    return this.#get('access', token);
  }
  async revokeAccessToken(token) {
    await this.#delete('access', token);
  }

  // -- refresh tokens ------------------------------------------------------
  async saveRefreshToken(token) {
    await this.#save('refresh', token.token, token);
  }
  async getRefreshToken(token) {
    return this.#get('refresh', token);
  }
  async revokeRefreshToken(token) {
    await this.#delete('refresh', token);
  }

  // -- clients (dynamic client registration) --------------------------------
  async getClient(clientId) {
    const { rows } = await this.pool.query('SELECT data FROM oauth_clients WHERE client_id = $1', [clientId]);
    return rows[0]?.data;
  }
  async registerClient(clientMetadata) {
    await this.pool.query(
      `INSERT INTO oauth_clients (client_id, data) VALUES ($1, $2)
       ON CONFLICT (client_id) DO UPDATE SET data = EXCLUDED.data`,
      [clientMetadata.client_id, JSON.stringify(clientMetadata)]
    );
    return clientMetadata;
  }
}
