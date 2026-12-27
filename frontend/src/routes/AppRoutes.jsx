import React from 'react';
import { Route, Routes, useParams } from 'react-router-dom';

import MarketPage from '../pages/MarketPage';
import DashboardPage from '../pages/DashboardPage';
import ProfilePage from '../pages/ProfilePage';
import ForgotPasswordPage from '../pages/ForgotPasswordPage';
import ResetPasswordPage from '../pages/ResetPasswordPage';
import VerifyEmailPage from '../pages/VerifyEmailPage';
import AdminPage from '../pages/AdminPage';

import { NotFound, Unauthorized } from '../pages/StatusPages';
import AuthRoute from './AuthRoute';
import { RequireAuth, RequireRole } from './guards';
import { slug, tabsFor } from './paths';

function Dashboard({ page }) {
  const { tab } = useParams();

  return !tab || tabsFor[page].some(t => slug(t) === tab)
    ? <DashboardPage />
    : <NotFound />;
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<MarketPage />} />
      <Route path="/auctions" element={<MarketPage />} />
      <Route path="/categories" element={<MarketPage />} />

      <Route path="/login" element={<AuthRoute mode="login" />} />
      <Route path="/register" element={<AuthRoute mode="register" />} />

      <Route path="/verify-email" element={<VerifyEmailPage />} />

      <Route
        path="/forgot-password"
        element={<ForgotPasswordPage />}
      />

      <Route
        path="/reset-password"
        element={<ResetPasswordPage />}
      />

      <Route element={<RequireAuth />}>
        <Route element={<RequireRole role="admin" />}>
          <Route path="/admin" element={<AdminPage />} />
        </Route>

        <Route path="/profile" element={<ProfilePage />} />

        <Route
          path="/dashboard/buyer/:tab?"
          element={<Dashboard page="Buyer dashboard" />}
        />

        <Route element={<RequireRole role="seller" />}>
          <Route
            path="/dashboard/seller/:tab?"
            element={<Dashboard page="Seller dashboard" />}
          />
        </Route>
      </Route>

      <Route path="/unauthorized" element={<Unauthorized />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
