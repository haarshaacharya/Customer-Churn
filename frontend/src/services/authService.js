import apiClient from './apiClient';

const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API !== 'false';
const AUTH_USER_KEY = 'churnguard_user';
const AUTH_TOKEN_KEY = 'churnguard_token';

const DEFAULT_MOCK_USERS = [
  {
    id: 'usr-1',
    name: 'Alex Morgan',
    email: 'analyst@churnguard.io',
    password: 'Password123!',
    role: 'Retention Lead',
  },
];

function getStoredMockUsers() {
  try {
    const raw = localStorage.getItem('churnguard_mock_users');
    if (!raw) return DEFAULT_MOCK_USERS;
    return [...DEFAULT_MOCK_USERS, ...JSON.parse(raw)];
  } catch {
    return DEFAULT_MOCK_USERS;
  }
}

function delay(ms = 400) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export const authService = {
  async login({ email, password }) {
    if (!USE_MOCK_API) {
      const response = await apiClient.post('/auth/login', { email, password });
      const { token, user } = response.data;
      localStorage.setItem(AUTH_TOKEN_KEY, token);
      localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
      return user;
    }

    await delay(450);
    const normalizedEmail = email.trim().toLowerCase();
    const matched = getStoredMockUsers().find(
      (u) => u.email.toLowerCase() === normalizedEmail && u.password === password
    );

    if (!matched) {
      const err = new Error('Invalid email or password.');
      err.status = 401;
      err.isUnauthorized = true;
      throw err;
    }

    const safeUser = {
      id: matched.id,
      name: matched.name,
      email: matched.email,
      role: matched.role,
    };

    localStorage.setItem(AUTH_TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(safeUser));
    return safeUser;
  },

  async register({ name, email, password }) {
    if (!USE_MOCK_API) {
      const response = await apiClient.post('/auth/register', {
        name,
        email,
        password,
      });
      const { token, user } = response.data;
      localStorage.setItem(AUTH_TOKEN_KEY, token);
      localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
      return user;
    }

    await delay(450);
    const normalizedEmail = email.trim().toLowerCase();
    const existing = getStoredMockUsers().find(
      (u) => u.email.toLowerCase() === normalizedEmail
    );

    if (existing) {
      throw new Error('An account with this email already exists.');
    }

    const newUser = {
      id: `usr-${Date.now()}`,
      name: name.trim(),
      email: normalizedEmail,
      password,
      role: 'Churn Analyst',
    };

    const customRaw = localStorage.getItem('churnguard_mock_users');
    const customUsers = customRaw ? JSON.parse(customRaw) : [];
    customUsers.push(newUser);
    localStorage.setItem('churnguard_mock_users', JSON.stringify(customUsers));

    const safeUser = {
      id: newUser.id,
      name: newUser.name,
      email: newUser.email,
      role: newUser.role,
    };

    localStorage.setItem(AUTH_TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(safeUser));
    return safeUser;
  },

  async logout() {
    if (!USE_MOCK_API) {
      try {
        await apiClient.post('/auth/logout');
      } catch {
        // Proceed with local cleanup even if backend session already expired.
      }
    }
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
  },

  getCurrentUser() {
    try {
      const token = localStorage.getItem(AUTH_TOKEN_KEY);
      const rawUser = localStorage.getItem(AUTH_USER_KEY);
      if (!token || !rawUser) return null;
      return JSON.parse(rawUser);
    } catch {
      return null;
    }
  },
};
