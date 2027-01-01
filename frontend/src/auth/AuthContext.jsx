
import React, { createContext, useContext, useEffect, useState } from 'react';
import * as client from '../api/client';

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    client.setExpiredHandler(() => setUser(null));
    client.refreshSession()
      .then(setUser)
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  const value = {
    user,
    ready,
    updateUser: setUser,

    login: async (id, password) => {
      setUser(await client.login(id, password));
    },

    register: async body => {
      return await client.register(body);
    },

    logout: async () => {
      await client.logout();
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
