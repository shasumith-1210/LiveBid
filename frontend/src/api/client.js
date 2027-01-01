
export const BASE = import.meta.env.VITE_API_URL || '';

let accessToken = null;
let onExpired = () => {};

export const setExpiredHandler = fn => {
  onExpired = fn;
};

export const getAccessToken = () => accessToken;

export class ApiError extends Error {
  constructor(message, status, code = null) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// Read CSRF token through the API.
const csrfToken = async () => (
  await send('/api/auth/csrf')
).csrf_token;

const sleep = ms => new Promise(done => setTimeout(done, ms));

const channel = 'BroadcastChannel' in window
  ? new BroadcastChannel('livebid-auth')
  : null;

if (channel) {
  channel.onmessage = () => {
    accessToken = null;
    onExpired();
  };
}

async function send(path, {
  method = 'GET',
  body,
  headers = {}
} = {}) {
  let response;
  const form = body instanceof FormData;

  try {
    response = await fetch(BASE + path, {
      method,
      credentials: 'include',
      headers: {
        ...(body && !form && {
          'Content-Type': 'application/json'
        }),
        ...(accessToken && {
          Authorization: 'Bearer ' + accessToken
        }),
        ...headers
      },
      body: form ? body : body && JSON.stringify(body)
    });
  } catch {
    throw new ApiError(
      'Cannot reach the server. Check your connection and try again.',
      0
    );
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message = response.status === 429
      ? 'Too many attempts. Please try again later.'
      : response.status >= 500
        ? 'Something went wrong on our side. Please try again.'
        : data?.error || 'Request failed.';

    throw new ApiError(message, response.status, data?.code || null);
  }

  return data;
}

// One refresh at a time.
let pending = null;

export function refreshSession() {
  const run = async () => {
    for (let attempt = 0; ; attempt++) {
      const token = await csrfToken();

      if (!token) {
        accessToken = null;
        return null;
      }

      try {
        const data = await send('/api/auth/refresh', {
          method: 'POST',
          headers: {
            'X-CSRF-Token': token
          }
        });

        accessToken = data.access_token;
        return data.user;
      } catch (error) {
        if (
          (error.status === 409 || error.status === 403) &&
          attempt < 5
        ) {
          await sleep(200 * (attempt + 1));
          continue;
        }

        if (error.status === 401 || error.status === 403) {
          accessToken = null;
          return null;
        }

        throw error;
      }
    }
  };

  pending ||= (
    navigator.locks
      ? navigator.locks.request('livebid-refresh', run)
      : run()
  ).finally(() => {
    pending = null;
  });

  return pending;
}

export async function api(path, options) {
  try {
    return await send(path, options);
  } catch (error) {
    if (error.status !== 401 || !accessToken) {
      throw error;
    }

    if (!await refreshSession()) {
      onExpired();
      throw error;
    }

    return send(path, options);
  }
}

export async function login(identifier, password) {
  const data = await send('/api/auth/login', {
    method: 'POST',
    body: {
      identifier,
      password
    }
  });

  accessToken = data.access_token;
  return data.user;
}

export const register = body => send('/api/auth/register', {
  method: 'POST',
  body
});

export async function logout() {
  await send('/api/auth/logout', {
    method: 'POST',
    headers: {
      'X-CSRF-Token': await csrfToken() || ''
    }
  });

  accessToken = null;
  channel?.postMessage('logout');
}

// Email verification
export const verifyEmail = token => send('/api/auth/verify-email', {
  method: 'POST',
  body: { token }
});

export const resendVerification = email => send(
  '/api/auth/resend-verification',
  {
    method: 'POST',
    body: { email }
  }
);

// Password reset
export const requestPasswordReset = email => send(
  '/api/auth/forgot-password',
  {
    method: 'POST',
    body: { email }
  }
);

export const resetPassword = (token, password) => send(
  '/api/auth/reset-password',
  {
    method: 'POST',
    body: { token, password }
  }
);
