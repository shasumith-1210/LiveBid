import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';

export function RequireAuth() {
 const { user, ready } = useAuth();
 const { pathname } = useLocation();
 if (!ready) return <div className="empty" role="status">Loading your session…</div>;
 return user ? <Outlet /> : <Navigate to="/login" replace state={{ from: pathname }} />;
}

export function RequireRole({ role }) {
 const { user } = useAuth();
 return user?.role === role ? <Outlet /> : <Navigate to="/unauthorized" replace />;
}
